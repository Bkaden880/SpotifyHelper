import streamlit as st

_CSS = """
<style>
#MainMenu, footer, [data-testid="stDecoration"] { visibility: hidden; }
.block-container { max-width: 1040px; padding-top: 2.2rem; }
h1 { font-size: 1.5rem !important; font-weight: 700; letter-spacing: -0.01em; padding: 0 0 .25rem; }
h2, h3 { font-size: 1.05rem !important; font-weight: 600; letter-spacing: 0; }
[data-testid="stCaptionContainer"] { color: #7d8a80; }

.stButton > button, .stLinkButton > a {
  border-radius: 4px; border: 1px solid #1f2a22; background: #0e130f; color: #e6ece7;
  font-weight: 500; transition: border-color .12s, background .12s;
}
.stButton > button:hover, .stLinkButton > a:hover { border-color: #1ed760; color: #1ed760; background: #0e130f; }
.stButton > button[kind="primary"], .stLinkButton > a[kind="primary"] {
  background: #1ed760; border-color: #1ed760; color: #000; font-weight: 600;
}
.stButton > button[kind="primary"]:hover, .stLinkButton > a[kind="primary"]:hover { background: #3ee878; color: #000; }

[data-baseweb="tab-list"] { gap: 1.25rem; border-bottom: 1px solid #1f2a22; }
[data-baseweb="tab"] { padding: .5rem 0; background: none; }
[data-baseweb="tab-highlight"] { background: #1ed760; height: 2px; }

[data-testid="stMetric"] { background: #0e130f; border: 1px solid #1f2a22; border-radius: 4px; padding: .8rem 1rem; }
[data-testid="stMetricLabel"] { color: #7d8a80; }
[data-testid="stMetricValue"] { color: #1ed760; font-variant-numeric: tabular-nums; }

input, textarea, [data-baseweb="select"] > div { border-radius: 4px !important; }
[data-testid="stSidebar"] { border-right: 1px solid #1f2a22; }
[data-testid="stChatMessage"] { background: transparent; border-top: 1px solid #1f2a22; border-radius: 0; }
hr { border-color: #1f2a22; }

.stats { display: grid; grid-template-columns: repeat(4, 1fr); gap: .75rem; margin: .5rem 0 1.5rem; }
.stat { border: 1px solid #1f2a22; background: #0e130f; border-radius: 4px; padding: .9rem 1rem; }
.stat .label { color: #7d8a80; font-size: .72rem; text-transform: uppercase; letter-spacing: .08em; }
.stat .value { color: #1ed760; font-size: 1.35rem; font-weight: 700; margin-top: .25rem; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.artist-grid { display: grid; grid-template-columns: repeat(5, 1fr); gap: .75rem; margin-bottom: 1.5rem; }
.tile { position: relative; border: 1px solid #1f2a22; background: #0e130f; border-radius: 4px; padding: .75rem; text-align: center; transition: border-color .12s; }
.tile:hover { border-color: #1ed760; }
.tile img { width: 100%; aspect-ratio: 1; object-fit: cover; border-radius: 50%; background: #1f2a22; }
.tile .rank { position: absolute; top: .5rem; left: .65rem; font-size: .7rem; color: #1ed760; font-variant-numeric: tabular-nums; }
.tile .name { margin-top: .6rem; font-weight: 600; font-size: .85rem; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.tile .sub, .row .sub { color: #7d8a80; font-size: .75rem; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.track-list .row { display: flex; align-items: center; gap: .85rem; padding: .5rem 0; border-top: 1px solid #1f2a22; }
.track-list .rank { color: #7d8a80; font-size: .75rem; width: 1.4rem; font-variant-numeric: tabular-nums; }
.track-list img { width: 40px; height: 40px; border-radius: 2px; object-fit: cover; background: #1f2a22; }
.track-list .meta { flex: 1; min-width: 0; }
.track-list .name { font-size: .9rem; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.track-list .dur { color: #7d8a80; font-size: .75rem; font-variant-numeric: tabular-nums; }
.empty { color: #7d8a80; font-size: .85rem; padding: .5rem 0; }
.hbar { display: grid; grid-template-columns: 8.5rem 1fr 2rem; align-items: center; gap: .6rem; margin: .45rem 0; font-size: .8rem; }
.hbar .lbl { color: #e6ece7; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.hbar .track { background: #0e130f; height: 8px; border-radius: 2px; }
.hbar .track span { display: block; height: 100%; background: #1ed760; border-radius: 2px; }
.hbar .cnt { color: #7d8a80; text-align: right; font-variant-numeric: tabular-nums; }
.cols { display: flex; align-items: flex-end; gap: 3px; height: 150px; padding-top: .5rem; }
.col { flex: 1; height: 100%; display: flex; flex-direction: column; justify-content: flex-end; align-items: center; min-width: 0; }
.col .fill { width: 100%; background: #1ed760; border-radius: 2px 2px 0 0; min-height: 2px; opacity: .9; }
.col:hover .fill { opacity: 1; }
.col .lbl { color: #7d8a80; font-size: .62rem; margin-top: .3rem; white-space: nowrap; overflow: visible; }
@media (max-width: 700px) { .stats { grid-template-columns: repeat(2, 1fr); } .artist-grid { grid-template-columns: repeat(2, 1fr); } }
</style>
"""


def apply_style() -> None:
    st.markdown(_CSS, unsafe_allow_html=True)
