"""Streamlit Community Cloud entrypoint with a read-only database account."""
from pathlib import Path
import runpy
import tempfile

import streamlit as st
import cloud


@st.cache_data(ttl=300,show_spinner=False)
def current():
    return cloud.status(st.secrets['ANOMALY_READER_DSN'])[0]


@st.cache_resource(max_entries=2,show_spinner='Memuat hasil pemindaian…')
def bundle(version):
    folder=tempfile.TemporaryDirectory(prefix='anomaly-')
    if cloud.download(st.secrets['ANOMALY_READER_DSN'],Path(folder.name))!=version:
        current.clear()
        raise RuntimeError('Snapshot changed')
    return folder


try:
    version=current()
    folder=bundle(version)
    st.session_state.market_snapshot=(version,folder)
except Exception:
    if 'market_snapshot' not in st.session_state:
        st.error('Data pasar gagal dimuat. Silakan coba lagi nanti.')
        st.stop()
    version,folder=st.session_state.market_snapshot
    st.warning('Menampilkan data terakhir selama koneksi terputus.')


@st.fragment(run_every='5m')
def monitor():
    try:
        newer=current()
    except Exception:
        return
    if newer!=version:
        st.rerun()


monitor()
runpy.run_path(str(Path(__file__).with_name('app.py')),init_globals={'CLOUD_DATA':Path(folder.name)})
