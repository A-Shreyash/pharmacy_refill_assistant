"""Streamlit chat UI. Start with streamlit run app.py."""
import os
import streamlit as st
from pharmacy.backend import Pharmacy
from pharmacy.dialogue import Assistant
from pharmacy.nlu import GemmaNLU,RuleNLU
st.set_page_config(page_title='Group 145 | Refill assistant',page_icon='💊')
st.title('Pharmacy refill assistant')
st.caption('Group 145 • Synthetic demonstration only — no real medication orders')
mode=os.getenv('NLU_MODE','gemma')
@st.cache_resource
def load_nlu(mode):
    return RuleNLU() if mode=='rules' else GemmaNLU()
# The shared model is serialized across concurrent sessions.
import threading
@st.cache_resource
def inference_lock(): return threading.Lock()
if 'bot' not in st.session_state:
    try: st.session_state.bot=Assistant(Pharmacy(os.getenv('PHARMACY_DB','pharmacy.sqlite')),load_nlu(mode))
    except Exception as exc:
        st.error(f'Model/backend startup failed: {type(exc).__name__}. See README for access and dependencies.'); st.stop()
    st.session_state.messages=[]
st.sidebar.write('NLU mode: '+mode)
st.sidebar.write('Test IDs: RX1001, RX1002, RX1003, RX1004, RX1005')
st.sidebar.caption('Use fictional IDs only. New chat does not reset inventory.')
if st.sidebar.button('New chat'):
    st.session_state.bot=Assistant(st.session_state.bot.backend,st.session_state.bot.nlu); st.session_state.messages=[]
for role,msg in st.session_state.messages:
    with st.chat_message(role): st.write(msg)
if msg:=st.chat_input('Describe your refill request'):
    with inference_lock(): reply=st.session_state.bot.turn(msg)
    st.session_state.messages.extend([('user',msg),('assistant',reply)])
    st.rerun()
