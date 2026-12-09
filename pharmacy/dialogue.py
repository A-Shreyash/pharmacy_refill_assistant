"""State machine: collect -> validate -> review -> explicit confirm -> receipt."""
from dataclasses import dataclass, asdict
import re, uuid
from .backend import Rejected, ServiceError
from .nlu import literals

@dataclass
class State:
    rx: str | None = None
    method: str | None = None
    stage: str = 'collect'
    reviewed: dict | None = None
    token: str | None = None
    receipt: dict | None = None

class Assistant:
    def __init__(self, backend, nlu):
        self.backend,self.nlu=backend,nlu
        self.state=State()
    def invalidate(self):
        self.state.stage='collect'; self.state.reviewed=None; self.state.token=None
    def turn(self,text):
        text=text.strip(); s=self.state
        if not text or len(text)>1000: return 'Enter a message of 1 to 1000 characters.'
        normalized=re.sub(r'[.!]+$','',text.lower()).strip()
        if normalized in ('cancel','start over','reset','no','no thanks'):
            self.state=State(); return 'Current conversation cleared. No additional request was placed.'
        if normalized in ('confirm','yes','yes please','confirm refill','place request'):
            if s.stage=='done': return self.receipt_text(s.receipt)+' (Already recorded; no duplicate.)'
            if s.stage!='review' or not s.token: return 'Nothing is ready to confirm. Provide a prescription ID and pickup or delivery first.'
            try:
                s.receipt=self.backend.place(s.rx,s.method,s.token,s.reviewed)
            except Rejected as exc:
                self.invalidate(); return str(exc)+' No new request was placed. Say review to check again.'
            except ServiceError as exc:
                return str(exc)+' No success is confirmed. Retry confirm with the same request token.'
            s.stage='done'; return self.receipt_text(s.receipt)
        ids, methods=literals(text)
        if len(ids)>1 or len(methods)>1:
            if s.stage!='done': self.invalidate()
            return 'Ambiguous reference. Provide one prescription ID and choose one of pickup or delivery.'
        if normalized in ('review','check again','retry'):
            if s.stage=='done': return self.receipt_text(s.receipt)
            return self.review()
        try:
            slots=self.nlu.parse(text,{'rx':s.rx,'method':s.method,'stage':s.stage})
        except Exception:
            if s.stage!='done': self.invalidate()
            return 'Language service could not interpret that message. Please rephrase; no new request was placed.'
        if slots.intent=='out_of_scope':
            if s.stage!='done': self.invalidate()
            return 'I only handle mock pharmacy refills, not medical advice or unrelated requests.'
        if slots.intent!='refill' and not slots.rx and not slots.method:
            if s.stage!='done': self.invalidate()
            return 'I can help refill a synthetic prescription. Provide an RX ID or choose pickup or delivery.'
        if s.stage=='done':
            self.state=s=State()
        # Every new valid slot message invalidates a previous confirmation.
        self.invalidate()
        if slots.rx and slots.rx!=s.rx:
            s.rx=slots.rx; s.method=None
        if slots.method: s.method=slots.method
        return self.review()
    def review(self):
        s=self.state
        self.invalidate()
        if not s.rx: return 'What is your synthetic prescription ID (for example RX1001)?'
        try:
            row=self.backend.lookup(s.rx)
            self.backend.validate(row)
            details=f"{s.rx} ({row['item']}): {row['refills']} refill(s) remaining; {row['stock']} unit(s) in stock."
            if not s.method: return details+' Would you prefer pickup or delivery?'
            self.backend.validate(row,s.method)
        except Rejected as exc:
            return str(exc)+' No new request was placed.'
        except ServiceError:
            return 'Lookup service unavailable. Say review to retry. No new request was placed.'
        s.reviewed=row; s.token=uuid.uuid4().hex; s.stage='review'
        return details+f' Review: one mock refill via {s.method}. Type confirm to place the request, or change your choice.'
    @staticmethod
    def receipt_text(r):
        return f"Mock refill request recorded: {r['id']} for {r['rx']}, via {r['method']}. One refill reserved. No real medication was ordered."
