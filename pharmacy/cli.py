import argparse
from .backend import Pharmacy
from .dialogue import Assistant
from .nlu import GemmaNLU, RuleNLU

def main():
    p=argparse.ArgumentParser(); p.add_argument('--nlu',choices=['gemma','rules'],default='gemma'); p.add_argument('--db',default='pharmacy.sqlite'); a=p.parse_args()
    nlu=GemmaNLU() if a.nlu=='gemma' else RuleNLU()
    bot=Assistant(Pharmacy(a.db),nlu)
    print(f'Group 145 | Pharmacy refill assistant | {nlu.name} | synthetic records only. Type /quit to exit.')
    while True:
        try: message=input('You: ')
        except (EOFError,KeyboardInterrupt): break
        if message=='/quit': break
        print('Assistant:',bot.turn(message))
if __name__=='__main__': main()
