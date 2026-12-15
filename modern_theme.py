import streamlit as st


def apply_modern_theme():
    st.markdown("""
    <style>
    :root{--g:#169B62;--dk:#0B2E22;--gold:#C59B27;--bg:#F6F5F0;--r:18px}
    .stApp{background:var(--bg)}
    .hero-banner{background:linear-gradient(135deg,rgba(11,46,34,.96),rgba(30,96,71,.92));
      backdrop-filter:blur(8px);border:none;border-radius:var(--r);
      box-shadow:0 20px 50px -20px rgba(11,46,34,.55)}
    .timeline-detail-card,.context-banner,.archive-dossier-box,.comment-card,.welcome-strip{
      border:1px solid rgba(0,0,0,.06)!important;border-radius:var(--r)!important;
      box-shadow:0 1px 2px rgba(0,0,0,.04),0 8px 24px -12px rgba(0,0,0,.12);
      transition:transform .2s ease,box-shadow .2s ease}
    .timeline-detail-card:hover,.comment-card:hover{transform:translateY(-2px);
      box-shadow:0 14px 32px -14px rgba(0,0,0,.2)}
    button[data-baseweb="tab"]{border-radius:999px!important;margin-right:6px;padding:6px 16px}
    button[data-baseweb="tab"][aria-selected="true"]{background:var(--dk);color:#fff!important}
    div[data-baseweb="tab-highlight"],div[data-baseweb="tab-border"]{display:none}
    .stButton>button{border-radius:999px;border:1px solid var(--gold);transition:all .15s}
    .stButton>button:hover{background:var(--dk);color:#fff;border-color:var(--dk)}
    .stImage img{border-radius:14px}
    @media (prefers-reduced-motion:reduce){*{transition:none!important;animation:none!important}}
    </style>""", unsafe_allow_html=True)
