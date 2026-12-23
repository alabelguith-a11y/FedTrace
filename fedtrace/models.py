"""Model families trained by the federation.

A model or an update is always a {name: numeric array} document, so hashing, storage,
signatures and certification are the same for every family. `c` is the experiment
configuration; inference only needs its anchored `model` and `dimensions`.
"""
import numpy as np

HIDDEN = {'logistic': (), 'mlp': (32, 16)}
LEARNING_RATE = {'logistic': .01, 'mlp': .01, 'xgboost': .3}
FAMILIES = tuple(LEARNING_RATE)


def network(c, weights=None):
    import torch  # on use only: the XGBoost family runs without it
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    sizes = (c['dimensions'], *HIDDEN[c['model']], 1)
    layers = [layer for a, b in zip(sizes, sizes[1:]) for layer in (torch.nn.Linear(a, b), torch.nn.ReLU())]
    net = torch.nn.Sequential(*layers[:-1])
    if weights:
        net.load_state_dict({k: torch.tensor(v) for k, v in weights.items()})
    return net


def ensemble(weights, x, **options):
    """Weighted sum of the boosters' predictions, 0 when there is none yet."""
    import xgboost
    data = xgboost.DMatrix(x, nthread=1)
    names = sorted(k for k in weights if k != 'scale')
    return sum(s * xgboost.Booster({'nthread': 1}, model_file=bytearray(weights[n].tobytes())).predict(data, **options)
               for s, n in zip(weights['scale'], names))


def initial(c):
    if c['model'] == 'xgboost':
        return {'scale': np.zeros(0, dtype='float32')}
    import torch
    torch.manual_seed(c['seed'])
    return {k: v.numpy() for k, v in network(c).state_dict().items()}


def logits(weights, x, c):
    if c['model'] == 'xgboost':
        return np.zeros(len(x), dtype='float32') + ensemble(weights, x, output_margin=True)
    import torch
    with torch.no_grad():
        return network(c, weights)(torch.tensor(x))[:, 0].numpy()


def train(parent, x, y, c, seed):
    """Local training from the parent model. Only the update is returned.

    An epoch is a pass over the local cases for a network, one more tree for XGBoost.
    """
    if c['model'] == 'xgboost':
        import xgboost
        data = xgboost.DMatrix(x, label=y, base_margin=logits(parent, x, c), nthread=1)
        booster = xgboost.train({'objective': 'binary:logistic', 'base_score': .5, 'max_depth': 3, 'eta': c['lr'],
                                 'nthread': 1, 'seed': seed}, data, num_boost_round=c['epochs'])
        return {'scale': np.ones(1, dtype='float32'), 'trees': np.frombuffer(booster.save_raw('json'), dtype='uint8')}
    import torch
    net = network(c, parent)
    torch.manual_seed(seed)
    optimizer = torch.optim.Adam(net.parameters(), lr=c['lr'])
    x, y = torch.tensor(x), torch.tensor(y)
    for _ in range(c['epochs']):
        for batch in torch.randperm(len(y)).split(16):
            optimizer.zero_grad()
            torch.nn.functional.binary_cross_entropy_with_logits(net(x[batch])[:, 0], y[batch]).backward()
            optimizer.step()
    return {k: v.numpy() - parent[k] for k, v in net.state_dict().items()}


def merge(parent, updates, shares, c):
    """FedAvg: weighted mean of the updates, over parameters or, for trees, over predictions."""
    if c['model'] == 'xgboost':
        if any(u['scale'].shape != (1,) for u in updates):
            raise ValueError('invalid_update')
        first = len(parent['scale'])
        return {**parent, **{'trees.%05d' % (first+i): u['trees'] for i, u in enumerate(updates)},
                'scale': np.concatenate([parent['scale'], *(u['scale']*s for u, s in zip(updates, shares))]).astype('float32')}
    return {k: (parent[k] + sum(u[k].astype('float64')*s for u, s in zip(updates, shares))).astype(parent[k].dtype) for k in parent}


def poison(update):
    """Demonstration attack: reverse and amplify. Trees are bytes, only their weight changes."""
    return {k: -30*v if v.dtype.kind == 'f' else v for k, v in update.items()}


def position(update, reference, c):
    """What the robust filter compares: parameters or, since tree structures have no distance, predictions."""
    if c['model'] == 'xgboost':
        return ensemble(update, reference, output_margin=True)
    return np.concatenate([update[k].ravel() for k in sorted(update)])


def explain(weights, row, c):
    """Share of each feature in the logit; intercept + contributions give the logit back."""
    if c['model'] == 'xgboost':
        *contributions, intercept = ensemble(weights, row[None], pred_contribs=True)[0].tolist()
        return {'method': 'tree_shap', 'intercept': intercept, 'contributions': contributions}
    import torch
    # Integrated gradients from the average case (0 once standardised): exact for the
    # logistic model, within about 0.01 logit for the network at 1024 steps.
    path = (((torch.arange(1024) + .5) / 1024)[:, None] * torch.tensor(row)).requires_grad_()
    gradient, = torch.autograd.grad(network(c, weights)(path).sum(), path)
    return {'method': 'integrated_gradients', 'intercept': float(logits(weights, np.zeros_like(row)[None], c)[0]),
            'contributions': (row * gradient.mean(0).numpy()).tolist()}
