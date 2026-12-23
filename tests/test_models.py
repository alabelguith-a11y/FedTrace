"""Model families: learning, aggregation, explanation and reproducibility, without any ledger."""
import numpy as np
import pytest
from fedtrace import models
from fedtrace.canonical import model_hash, metadata
from fedtrace.federation import aggregate, dataset, evaluate, metrics, split

families=pytest.mark.parametrize('model',models.FAMILIES)


def config(model,**changes):
    return {'model':model,'clinics':3,'epochs':6,'seed':42,'dimensions':6,'non_iid':True,
            'strategy':'robust','threshold':3.,'lr':models.LEARNING_RATE[model],**changes}


def updates(parent,c,round_id=1):
    parts=split(c)['clinics']
    return [models.train(parent,x,y,c,c['seed']+i*1000+round_id) for i,(x,y) in enumerate(parts)],[len(y) for _,y in parts]


@pytest.fixture(scope='module')
def federated():
    """Three federated rounds per family, in one process."""
    result={}
    for model in models.FAMILIES:
        c=config(model);weights=models.initial(c)
        for r in range(1,4):
            found,samples=updates(weights,c,r)
            weights,accepted,_=aggregate(weights,found,samples,c)
            assert accepted==[0,1,2]
        result[model]=c,weights
    return result


@families
def test_federated_rounds_improve_the_initial_model(federated,model):
    c,weights=federated[model]
    before,after=evaluate(models.initial(c),c)['test'],evaluate(weights,c)['test']
    assert after['auc']>.8 and after['log_loss']<before['log_loss']


def test_nonlinear_families_capture_the_interaction_logistic_misses(federated):
    auc={model:evaluate(weights,c)['test']['auc'] for model,(c,weights) in federated.items()}
    assert auc['mlp']>auc['logistic']+.03 and auc['xgboost']>auc['logistic']+.03


@families
def test_explanation_adds_up_to_the_logit(federated,model):
    c,weights=federated[model]
    for row in dataset(c)[0][:5]:
        explained=models.explain(weights,row,c)
        assert len(explained['contributions'])==6
        assert explained['intercept']+sum(explained['contributions'])==pytest.approx(float(models.logits(weights,row[None],c)[0]),abs=.01)


@families
def test_same_training_gives_the_same_fingerprint(model):
    c=config(model)
    parent=models.initial(c)
    assert model_hash(parent)==model_hash(models.initial(c))
    x,y=split(c)['clinics'][0]
    assert model_hash(models.train(parent,x,y,c,7),'update')==model_hash(models.train(parent,x,y,c,7),'update')


@families
def test_poisoned_clinic_is_rejected_by_robust_and_kept_by_fedavg(model):
    c=config(model);parent=models.initial(c)
    found,samples=updates(parent,c)
    found[2]=models.poison(found[2])
    robust,accepted,rejected=aggregate(parent,found,samples,c)
    average,everyone,none=aggregate(parent,found,samples,c,'fedavg')
    assert accepted==[0,1] and list(rejected)==[2] and everyone==[0,1,2] and not none
    assert evaluate(robust,c)['test']['auc']>evaluate(average,c)['test']['auc']


def test_tree_ensembles_are_averaged_by_declared_samples():
    c=config('xgboost');parent=models.initial(c)
    found,_=updates(parent,c)
    x=dataset(c)[0][:20]
    parent=models.merge(parent,found[:1],[1.],c)
    merged=models.merge(parent,found[1:],[.25,.75],c)
    alone=[models.logits(models.merge(models.initial(c),[u],[1.],c),x,c) for u in found]
    assert np.allclose(models.logits(merged,x,c),alone[0]+.25*alone[1]+.75*alone[2],atol=1e-5)


@pytest.mark.parametrize('non_iid',[True,False])
def test_server_holdout_and_clinics_never_share_a_case(non_iid):
    c=config('logistic',non_iid=non_iid);parts=split(c)
    slices=[parts['validation'],parts['test'],*parts['clinics']]
    rows=[row.tobytes() for x,_ in slices for row in x]
    assert len(rows)==len(set(rows)) and set(rows)=={row.tobytes() for row in dataset(c)[0]}
    clinics=[x for x,_ in parts['clinics']]
    assert len(clinics[0])<len(clinics[1])<len(clinics[2])
    if non_iid:
        assert clinics[0].sum(1).mean()<clinics[2].sum(1).mean()


def test_clinical_metrics_match_hand_computed_values():
    m=metrics(np.array([1,1,1,0,0]),np.array([2.,-1.,0.,0.,-3.]))
    # p>=0.5 for rows 0, 2, 3. Positive/negative pairs won: 6 total, 4 wins and 1 tie.
    assert m['sensitivity']==pytest.approx(2/3) and m['specificity']==pytest.approx(1/2) and m['accuracy']==pytest.approx(3/5)
    assert m['auc']==pytest.approx(4.5/6)


def test_metrics_of_a_single_class_stay_serializable():
    m=metrics(np.zeros(4),np.array([-1.,1.,-2.,-3.]))
    assert m['auc'] is None and m['sensitivity'] is None and m['specificity']==.75
    metadata(m)
