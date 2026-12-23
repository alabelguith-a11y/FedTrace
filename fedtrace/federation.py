"""Clinic worker is a separate interpreter. Only updates cross process boundaries."""
import argparse
import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np
from . import models
from .canonical import model_hash, metadata
from .identity import identity, sign
from .ledger import body
from .storage import Store

FEATURES = ['inflammation_synthetique', 'auto_anticorps_synthetiques', 'fatigue_synthetique',
            'douleur_synthetique', 'marqueur_synthetique', 'age_standardise_synthetique']


def dataset(c):
    """Whole cohort: features then 0/1 labels. A real dataset plugs in here, with its column names
    in FEATURES: numeric, standardised, without missing values. Inference refuses beyond +/-10."""
    count, dimensions = 400*c['clinics'], c['dimensions']
    rng = np.random.default_rng(c['seed'])
    x = rng.normal(0, 1, (count, dimensions)).astype('float32')
    truth = np.resize(np.array([1.2, -0.8, 0.6, 0.3, -0.4, 0.2]), dimensions)
    # Inflammation and auto-antibodies also act together, which a linear model cannot express.
    logits = x @ truth + 1.5*x[:, 0]*x[:, 1 % dimensions] + rng.normal(0, 0.7, count)
    return x, (logits > 0).astype('float32')


def split(c):
    """Server validation and test cases, then one separate slice per clinic (spec §12)."""
    x, y = dataset(c)
    rng = np.random.default_rng(c['seed'] + 1)
    rows = rng.permutation(len(y))
    held = len(y)*15//100
    rest = rows[2*held:]
    if c['non_iid']:
        # Noisy sort on a feature score, so each clinic gets a shifted but overlapping slice.
        rest = rest[np.argsort(x[rest].sum(1) + rng.normal(0, np.sqrt(c['dimensions']), len(rest)), kind='stable')]
    volumes = np.arange(c['clinics']) + 3  # unequal on purpose: 3:4:5 for three clinics
    slices = np.split(rest, np.cumsum(volumes)[:-1]*len(rest)//volumes.sum())
    return {'validation': (x[rows[:held]], y[rows[:held]]), 'test': (x[rows[held:2*held]], y[rows[held:2*held]]),
            'clinics': [(x[s], y[s]) for s in map(rng.permutation, slices)]}


def metrics(y, logits):
    """Rates at probability 0.5 and ROC AUC. None when the class a rate needs is absent."""
    y, positive = y > .5, logits >= 0
    ill, healthy = int(y.sum()), int((~y).sum())
    p = 1 / (1 + np.exp(-np.clip(logits, -40, 40)))
    _, group, size = np.unique(logits, return_inverse=True, return_counts=True)
    ranks = (np.cumsum(size) - (size-1)/2)[group]  # tied scores share their mean rank
    return {'accuracy': float(np.mean(positive == y)),
            'sensitivity': float(positive[y].mean()) if ill else None,
            'specificity': float((~positive[~y]).mean()) if healthy else None,
            'auc': float((ranks[y].sum() - ill*(ill+1)/2) / (ill*healthy)) if ill and healthy else None,
            'log_loss': float(-np.mean(np.log(np.where(y, p, 1-p) + 1e-7)))}


def evaluate(weights, c):
    parts = split(c)
    return {name: metrics(parts[name][1], models.logits(weights, parts[name][0], c)) for name in ('validation', 'test')}


def aggregate(parent, updates, samples, c, strategy=None):
    """New global model, with the accepted and rejected updates."""
    strategy = strategy or c['strategy']
    if strategy not in ('fedavg', 'robust') or c['threshold'] <= 1:
        raise ValueError('invalid_aggregation')
    reference = split(c)['validation'][0]
    vectors = np.stack([models.position(u, reference, c) for u in updates])
    distances = np.linalg.norm(vectors - np.median(vectors, axis=0), axis=1)
    cutoff = max(float(np.median(distances))*c['threshold'], 1e-6)
    accepted = [i for i, d in enumerate(distances) if strategy == 'fedavg' or d <= cutoff]
    if not accepted:
        raise ValueError('no_accepted_contributions')
    total = sum(samples[i] for i in accepted)
    weights = models.merge(parent, [updates[i] for i in accepted], [samples[i]/total for i in accepted], c)
    rejected = {i: 'distance %.6f > seuil %.6f' % (distances[i], cutoff) for i in range(len(updates)) if i not in accepted}
    return weights, accepted, rejected


def launch_clinics(home, config, round_id, parent, parent_path):
    store = Store(home)
    request_paths = []
    for i in range(config['clinics']):
        name = 'clinic-%d' % (i+1)
        req = dict(config=config, round=round_id, parent=parent, parent_path=parent_path,
                   clinic=name, index=i, home=str(Path(home).resolve()))
        relative = '%s/r%d/%s-request.json' % (config['experiment'], round_id, name)
        store.write_bytes(relative, metadata(req))
        request_paths.append(store.path(relative))
    def run(path):
        proc = subprocess.run([sys.executable, '-m', 'fedtrace.federation', str(path)], capture_output=True, text=True,
                              env={**os.environ, 'OMP_NUM_THREADS': '1', 'MKL_NUM_THREADS': '1'}, timeout=180)
        if proc.returncode:
            raise RuntimeError(proc.stderr)
        return json.loads(proc.stdout)
    with ThreadPoolExecutor(max_workers=config['clinics']) as pool:
        return list(pool.map(run, request_paths))


def worker(request):
    c, i, r = request['config'], request['index'], request['round']
    seed = c['seed'] + i*1000 + r
    store = Store(request['home'])
    parent = store.load_model(request['parent_path'])
    # Clinic slice of the shared synthetic cohort, then local train 60%, validation 20%, test 20%.
    x, y = split(c)['clinics'][i]
    a, b = int(len(y)*.6), int(len(y)*.8)
    update = models.train(parent, x[:a], y[:a], c, seed)
    correct = (models.logits(models.merge(parent, [update], [1.], c), x, c) >= 0) == y
    # Partitions remain on the same host in this pedagogical prototype, never returned to server.
    local_metrics = {'validation_accuracy': float(correct[a:b].mean()), 'test_accuracy': float(correct[b:].mean())}
    if c['poison'] and i == c['clinics']-1:
        update = models.poison(update)
    relative = '%s/r%d/%s-update.npz' % (c['experiment'], r, request['clinic'])
    store.save_model(relative, update)
    record = body('contribution', '%s:r%d:%s' % (c['experiment'],r,request['clinic']), request['clinic'], c['experiment'], r,
                  key='%s:%s' % (c['experiment'],request['clinic']), hash=model_hash(update,'update'), samples=a,
                  parent=request['parent'], privacy={'differential_privacy': False, 'secure_aggregation': False},
                  training={'model':c['model'], 'epochs':c['epochs'], 'lr':c['lr'], 'seed':seed, 'cohort_seed':c['seed'],
                            'cohort_partition':'%d/%d' % (i+1, c['clinics']), 'partition':'60/20/20', 'non_iid':c['non_iid'], 'dimensions':c['dimensions']}, metrics=local_metrics)
    return {'envelope': sign(record, identity(request['home'], request['clinic'])), 'artifact':relative, 'pid':os.getpid()}


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('request')
    args = parser.parse_args()
    print(json.dumps(worker(json.loads(Path(args.request).read_text(encoding='utf-8')))))
