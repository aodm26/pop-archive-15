import streamlit as st


def apply_modern_theme():
    st.markdown("""
    <style>
    :root{--g:#169B62;--dk:#0B2E22;--gold:#C59B27;--bg:#FAF9F5;--ink:#1C2522;--r:16px}
    .stApp{background-color:var(--bg);color:var(--ink)}
    .hero-banner{background:linear-gradient(135deg,#0B2E22 0%,#154734 55%,#1E6047 100%);
      color:#FFFFFF;border:1.5px solid var(--gold);border-radius:var(--r);
      box-shadow:0 12px 28px rgba(11,46,34,.18)}
    .timeline-detail-card,.context-banner,.archive-dossier-box,.comment-card,.welcome-strip{
      border-radius:var(--r);
      box-shadow:0 1px 2px rgba(0,0,0,.04),0 8px 24px -12px rgba(0,0,0,.12)}
    button[data-baseweb="tab"]{border-radius:999px!important;margin-right:6px;padding:6px 14px;
      background:#F4F3EE!important;color:#113829!important;opacity:1!important}
    button[data-baseweb="tab"][aria-selected="true"]{background:var(--dk)!important;color:#FFFFFF!important}
    button[data-baseweb="tab"][aria-selected="true"] *{color:#FFFFFF!important}
    div[data-baseweb="tab-highlight"],div[data-baseweb="tab-border"]{display:none}
    .stButton>button{border-radius:10px;border:1.5px solid var(--gold);background:#FFFFFF!important;
      color:#113829!important;transition:all .15s}
    .stButton>button:hover{background:var(--dk)!important;color:#FFFFFF!important;border-color:var(--dk)!important}
    .stImage img{border-radius:12px}
    @media (max-width:768px){
      .stApp,.stApp [data-testid="stAppViewContainer"],.stApp [data-testid="stMain"]{
        background-color:#FAF9F5!important;color:#1C2522!important}
      .stMarkdown,.stMarkdown p,.stMarkdown li,.stMarkdown span,.stMarkdown label,label{
        color:#1C2522!important}
      .hero-banner,.hero-banner *{color:#FFFFFF!important}
    }
    @media (prefers-reduced-motion:reduce){*{transition:none!important;animation:none!important}}
    </style>""", unsafe_allow_html=True)
