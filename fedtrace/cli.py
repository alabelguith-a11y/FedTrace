import argparse
import json
import os
from .ledger import Unavailable
from .models import FAMILIES
from .service import Service


def main():
    parser=argparse.ArgumentParser(description='FedTrace synthetic academic prototype')
    parser.add_argument('command',choices=['demo','serve','token','status','resume'])
    parser.add_argument('--home',default=os.getenv('FEDTRACE_HOME','runtime/demo'))
    parser.add_argument('--rounds',type=int,default=3)
    parser.add_argument('--clinics',type=int,default=3)
    parser.add_argument('--epochs',type=int,default=6)
    parser.add_argument('--seed',type=int,default=42)
    parser.add_argument('--strategy',choices=['robust','fedavg'],default='robust')
    parser.add_argument('--model',choices=FAMILIES,default='mlp')
    parser.add_argument('--poison',action='store_true')
    parser.add_argument('--port',type=int,default=8000)
    args=parser.parse_args()
    os.environ['FEDTRACE_HOME']=args.home  # read by the server in fedtrace.api
    s=Service(args.home)
    if args.command=='demo':
        s.run(model=args.model,rounds=args.rounds,clinics=args.clinics,epochs=args.epochs,seed=args.seed,strategy=args.strategy,poison=args.poison)
        decision=s.infer()
        print(json.dumps({'decision':decision,'verification':s.verify(decision['id']),
                          'provenance':s.ledger.provenance(decision['id'])},ensure_ascii=False,indent=2))
    elif args.command=='serve':
        import uvicorn
        print('Demo API token (local custodian / clinic-1): '+s.store.get('api_token'))
        uvicorn.run('fedtrace.api:app',host='127.0.0.1',port=args.port)
    elif args.command=='token':
        print(s.store.get('api_token'))
    elif args.command=='resume':
        print(json.dumps(s.advance(force=True)))
    else:
        print(json.dumps(s.status(),indent=2,ensure_ascii=False))


if __name__=='__main__':
    try:
        main()
    except Unavailable as exc:
        raise SystemExit('Ledger unavailable: %s\nStart the network: python -m scripts.network\nNothing is lost, then continue with: python -m fedtrace.cli resume'%exc)
