from html import escape

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

from sources import DATA, SECTORS

DATA=globals().get('CLOUD_DATA',DATA)

st.set_page_config(page_title='NusaAnomaly · BEI',page_icon='📡',layout='wide')
st.html("""<style>
.block-container{padding-top:2.4rem;max-width:1520px}
h1,h2,h3{letter-spacing:-.035em}
.brand{font-size:27px;font-weight:750;letter-spacing:-1px}
.brand b{color:#39d6b2}
.kicker{color:#8da4bd;font-size:11px;letter-spacing:2px;font-weight:650}
[data-testid=stMetric]{border-top:1px solid #294055;padding:12px 0}
[data-testid=stMetricValue]{font-variant-numeric:tabular-nums;font-size:27px}
</style>""")
st.html('<div class="brand">Nusa<b>Anomaly</b></div><div class="kicker">BURSA EFEK INDONESIA &nbsp; / &nbsp; RADAR HARIAN</div>')


@st.cache_data(max_entries=4)
def load(path,stamp):
    return pd.read_parquet(path)


def read(name):
    path=DATA/(name+'.parquet')
    return load(path,path.stat().st_mtime_ns)


sources={k:t for k,t in [('yahoo','Yahoo Finance'),('archive','Arsip IDX-Dataset')] if (DATA/(k+'_scores.parquet')).exists()}
if not sources:
    st.info('Jalankan python sources.py lalu python scanner.py untuk membuat pemindaian pertama.')
    st.stop()
with st.sidebar:
    st.header('Pengaturan')
    src=st.selectbox('Sumber harga',list(sources),format_func=sources.get)
    scores=read(src+'_scores')
    raw=read(src)
    dates=sorted(set(scores.Date),reverse=True)
    day=st.selectbox('Sesi perdagangan',dates,format_func=lambda t:pd.Timestamp(t).strftime('%d %b %Y'))
    threshold=st.slider('Ambang skor anomali',50,99,95)
    st.caption('Skor 0–100 merangkum peringkat empat metode pada sesi yang sama. Skor tinggi menunjukkan pola yang jarang terjadi.')
    st.divider()
    st.caption('Riset eksploratif. Lonjakan harga atau volume tidak membuktikan manipulasi dan tidak menjamin arah harga berikutnya.')

today=scores[scores.Date==day].copy()
active=today[today.Score>=threshold]
coverage=raw.loc[(raw.Date==day)&~raw.Ticker.isin(SECTORS),'Ticker'].nunique()
st.caption(f'{sources[src]}   /   {day:%d %b %Y}   ·   {coverage} saham dengan data sesi ini   ·   Harga penutupan dalam rupiah')
if src=='archive' or (pd.Timestamp.now(tz='Asia/Jakarta').date()-day.date()).days>4:
    st.warning('Tampilan historis. Perhatikan tanggal sesi sebelum membaca sinyal.')
a,b,c,e=st.columns(4)
a.metric('Saham lolos filter',len(today))
b.metric(f'Skor ≥ {threshold}',len(active))
c.metric('Volume ≥ 3× rerata',int((today.relative>=3).sum()))
e.metric('Menguat / melemah',f'{(today.change>0).sum()} / {(today.change<0).sum()}')
page=st.segmented_control('Halaman',['Pemindai','Peta sektor','Uji historis','Metode'],default='Pemindai',required=True,label_visibility='collapsed')
green,red='#39d6b2','#ff7884'


def plot(fig,height):
    fig.update_layout(height=height,margin=dict(l=4,r=8,t=12,b=8),showlegend=False,
                      paper_bgcolor='rgba(0,0,0,0)',plot_bgcolor='rgba(0,0,0,0)',
                      font_color='#a8b9ce',hovermode='x unified')
    fig.update_yaxes(gridcolor='#223246',side='right')
    fig.update_xaxes(showgrid=False)
    st.plotly_chart(fig,theme=None,width='stretch',config={'displaylogo':False})


if page=='Pemindai':
    left,right=st.columns([1.15,1],gap='large')
    with left:
        st.subheader('Peringkat anomali')
        st.caption('**Skor 99** berarti pola harga dan volume sangat tidak biasa dibanding saham lain pada sesi ini. '
                   'Harga bisa naik atau turun. Skor 99 tidak berarti peluang naik 99%.')
        with st.expander('Cara membaca skor dan memilih ambang'):
            st.write(f'Pilih filter **Anomali** untuk melihat saham dengan skor minimal **{threshold}**. '
                     'Naikkan ambang untuk mempersempit daftar. Filter tidak mengubah skor.')
            st.write('Lihat **Δ %** untuk arah harga. **Vol. relatif** 3× berarti volume tiga kali rata-rata '
                     '20 sesi sebelumnya. **Z** menunjukkan seberapa jauh perubahan harga menyimpang '
                     'dari rata-ratanya selama periode itu.')
            st.markdown("""
Setiap metode memberi peringkat di antara saham yang lolos penyaringan pada sesi yang sama.
Semakin tinggi persentilnya, semakin tidak biasa polanya.

- **Isolation Forest** mengukur seberapa mudah pola dipisahkan dari data historis.
- **Local Outlier Factor** mengukur seberapa terpencil pola dibanding pola historis yang paling mirip.
- **Autoencoder** mengukur seberapa sulit model membentuk kembali pola yang diamati.
- **Z-score absolut** mengukur besar penyimpangan perubahan harga tanpa memperhitungkan arahnya.

Skor akhir adalah rata-rata empat persentil. Skor 99 tidak otomatis menempatkan saham di 1% teratas.
Pilih baris saham untuk melihat perhitungannya di bawah grafik.
""")
        search,filter_col=st.columns([2,1])
        q=search.text_input('Cari emiten',placeholder='Kode atau nama perusahaan',label_visibility='collapsed').strip()
        mode=filter_col.selectbox('Filter',['Semua','Anomali','Naik','Turun','Volume ≥ 3×'],label_visibility='collapsed')
        frame={'Semua':today,'Anomali':active,'Naik':today[today.change>0],'Turun':today[today.change<0],'Volume ≥ 3×':today[today.relative>=3]}[mode]
        frame=frame[(frame.Ticker+' '+frame.Name).str.contains(q,case=False,regex=False,na=False)]
        if frame.empty:
            st.info('Tidak ada saham yang cocok dalam sesi dan filter ini.')
            st.stop()
        st.caption(f'{len(frame)} saham · Pilih baris untuk melihat grafik dan rincian skor.')
        table=frame[['Ticker','Score','Close','change','relative','z']].rename(columns=dict(Ticker='Kode',Score='Skor',Close='Harga',change='Δ %',relative='Vol. relatif',z='Z'))
        event=st.dataframe(table,hide_index=True,width='stretch',height=465,on_select='rerun',selection_mode='single-row',
            key=f'{src}-{day}-{mode}-{q}-{threshold}',column_config={
                'Skor':st.column_config.ProgressColumn(min_value=0,max_value=100,format='%.1f',color=green),
                'Δ %':st.column_config.NumberColumn(format='%+.2f%%'),
                'Harga':st.column_config.NumberColumn(format='%.0f'),
                'Vol. relatif':st.column_config.NumberColumn(format='%.2f×'),
                'Z':st.column_config.NumberColumn(format='%+.2f')})
        st.download_button('Unduh CSV',table.to_csv(index=False),f'radar-{day:%Y%m%d}.csv')
    with right:
        row=frame.iloc[event.selection.rows[0] if event.selection.rows else 0]
        code=row.Ticker
        st.subheader(f'{code}  ·  {row.Close:,.0f}')
        st.caption(row.Name)
        st.write(f'Perubahan **{row.change:+.2f}%**   ·   Volume **{row.relative:.2f}×** rerata 20 sesi   ·   Z **{row.z:+.2f}**')
        n=st.segmented_control('Rentang',[20,60,120],default=60,format_func=lambda x:f'{x} sesi',required=True,label_visibility='collapsed')
        hist=raw[(raw.Ticker==code)&(raw.Date<=day)].sort_values('Date').drop_duplicates('Date').tail(n)
        x=hist.Date.dt.strftime('%d %b %Y')
        f=make_subplots(rows=2,cols=1,shared_xaxes=True,row_heights=[.73,.27],vertical_spacing=.06)
        f.add_trace(go.Scatter(x=x,y=hist.Close,line=dict(color=green,width=2),name='Harga'),1,1)
        f.add_trace(go.Bar(x=x,y=hist.Volume,name='Volume',marker_color=[green if v>=0 else red for v in hist.Close-hist.Previous]),2,1)
        f.update_xaxes(type='category',nticks=4)
        plot(f,293)
        st.markdown(f'**Skor {code} · {row.Score:.1f}**')
        st.caption(f'Rata-rata empat persentil · ({row.IForest:.1f} + {row.LOF:.1f} + '
                   f'{row.AE:.1f} + {row.Z:.1f}) ÷ 4 ≈ {row.Score:.1f}')
        for key,label in [('IForest','Isolation Forest'),('LOF','Local Outlier Factor'),('AE','Autoencoder'),('Z','Z-score absolut')]:
            st.progress(float(row[key])/100,text=f'{label} · {row[key]:.1f}')
elif page=='Peta sektor':
    st.subheader('Perubahan indeks sektor')
    sectors=raw[(raw.Date==day)&raw.Ticker.isin(SECTORS)&(raw.Previous>0)].drop_duplicates('Ticker').copy()
    if sectors.empty:
        st.info('Indeks sektor tidak tersedia dari sumber ini. Pilih Arsip IDX-Dataset untuk melihat peta historis.')
    else:
        sectors['pct']=100*(sectors.Close/sectors.Previous-1)
        cols=st.columns(3)
        for i,r in enumerate(sectors.sort_values('pct',ascending=False).itertuples()):
            color=green if r.pct>=0 else red
            cols[i%3].html(f'<div style="padding:20px;background:{color}{min(110,15+int(abs(r.pct)*20)):02x};border-radius:8px">{escape(SECTORS[r.Ticker])}<br><b style="color:{color};font-size:25px">{r.pct:+.2f}%</b> &nbsp; {r.Ticker}</div>')
        st.caption(f'{len(sectors)} dari 11 indeks tersedia · warna menunjukkan perubahan harian.')
elif page=='Uji historis':
    st.subheader('Perubahan harga setelah lima sesi')
    st.caption(f'Anomali · skor ≥ {threshold}   /   Pembanding · skor < {threshold}. '
               'Ubah ambang skor di panel samping untuk membandingkan hasilnya.')
    past=scores[scores.Date<=day].copy()
    calendar=sorted(raw.Date[raw.Date<=day].unique())
    past=past[past.Date.isin(calendar[:-5])].dropna(subset=['forward'])
    past['Kelompok']=past.Score.ge(threshold).map({True:'Anomali',False:'Pembanding'})
    if past.empty:
        st.info('Belum ada hasil lengkap untuk lima sesi bursa. Pilih sesi perdagangan yang lebih baru.')
    else:
        stats=past.groupby('Kelompok').forward.agg(['size','mean','median',lambda x:100*(x>0).mean()])
        stats.columns=['Observasi','Rerata %','Median %','Naik %']
        st.caption(f'Tanggal sinyal {past.Date.min():%d %b %Y} – {past.Date.max():%d %b %Y} · Hasil hingga {day:%d %b %Y}')
        for col, label, rule in zip(st.columns(2), ['Anomali','Pembanding'], ['≥','<']):
            returns=past.loc[past.Kelompok==label,'forward']
            title=f'Naik setelah 5 sesi · skor {rule} {threshold}'
            if returns.empty:
                col.metric(title,'—')
                col.caption('Tidak ada observasi lengkap untuk kelompok ini.')
                continue
            rate=stats.loc[label,'Naik %']
            col.metric(title,f'{rate:.2f}%'.replace('.',','))
            col.caption(f'{(returns>0).sum():,} dari {len(returns):,} observasi naik'.replace(',','.'))
        st.write('**Naik** berarti harga penutupan pada sesi bursa kelima lebih tinggi daripada saat skor dicatat. '
                 'Harga tidak harus naik setiap hari. Harga yang tetap ikut dihitung dalam total observasi.')
        with st.expander('Cara membaca tabel dan grafik'):
            st.markdown("""
- **Observasi** adalah satu saham pada satu tanggal sinyal. Saham yang sama bisa muncul berkali-kali.
- **Naik %** dihitung dengan membagi jumlah observasi yang naik dengan seluruh observasi lengkap dalam kelompok itu, lalu dikalikan 100. Hasil tanpa data harga atau transaksi pada sesi kelima dikeluarkan.
- **Rerata %** adalah rata-rata perubahan harga. **Median %** adalah nilai tengah setelah perubahan diurutkan. Beberapa penurunan besar bisa membuat rerata negatif meski lebih dari separuh observasi naik.
- **Grafik** menunjukkan median perubahan per tanggal sinyal. Jika garis hijau di atas abu-abu tetapi di bawah nol, median kelompok anomali masih negatif, dengan penurunan lebih kecil daripada pembanding.

Persentase historis ini tidak memprediksi peluang naik satu saham tertentu.
""")
        st.dataframe(stats.round(2),width='stretch')
        st.caption('Periode bisa bertumpang tindih. Hasil historis tidak memperhitungkan biaya dan dividen.')
        f=go.Figure()
        for label,g in past.groupby('Kelompok'):
            values=g.groupby('Date').forward.median()
            f.add_scatter(x=values.index,y=values,name=label,line_color=green if label=='Anomali' else '#9caec9')
        st.write('Median perubahan lima sesi (%) menurut tanggal sinyal')
        plot(f,315)
        st.caption('Hijau · anomali   /   Abu-abu · pembanding')
else:
    st.subheader('Bagaimana skor dihitung?')
    st.markdown("""1. Pilih saham dengan transaksi hari ini dan median nilai transaksi perkiraan minimal Rp100 juta per sesi dalam 20 observasi sebelumnya.
2. Bandingkan perubahan harga dengan rerata dan simpangan baku historis (minimum 0,5 poin persentase). Hitung rasio volume terhadap rerata 20 observasi sebelumnya.
3. Latih tiga model pada data sebelum 60 sesi uji. Model memakai Z-score harga, log rasio volume dan log volatilitas. Autoencoder mengukur galat rekonstruksi.
4. Ambil rerata persentil Isolation Forest, LOF, autoencoder dan nilai absolut Z-score untuk setiap sesi. Skor 95 bukan probabilitas 95%.

**Keterbatasan** · Harga mentah dapat terpengaruh aksi korporasi. Cakupan tergantung sumber dan direktori historis. Sesi tanpa transaksi serta data yang hilang dapat memengaruhi hasil.

Sumber data · [IDX-Dataset](https://github.com/Pholenk/IDX-Dataset) oleh Bramanditya Adi Prabowo (ODbL 1.0) dan Yahoo Finance.""")
