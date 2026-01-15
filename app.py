import streamlit as st
import pandas as pd
import yfinance as yf
from tqdm import tqdm
import time

# --- CONFIGURAÇÃO DA PÁGINA ---
st.set_page_config(page_title="Screener B3 Pro", layout="wide")

st.title("📊 Screener de Valuation B3")
st.markdown("Filtre ações por Setor e Recomendação baseada em Graham, Bazin e Gordon.")

# --- LISTA DE SETORES ---
setores_tickers = {
    "Bancos": ["BBAS3.SA", "ITUB4.SA", "BBDC4.SA", "SANB11.SA", "BPAC11.SA", "ABCB4.SA"],
    "Energia": ["TAEE11.SA", "TRPL4.SA", "EGIE3.SA", "CPLE6.SA", "ELET3.SA", "ALUP11.SA", "EQTL3.SA", "CMIG4.SA"],
    "Saneamento/Seguros": ["SAPR11.SA", "SBSP3.SA", "CSMG3.SA", "BBSE3.SA", "CXSE3.SA", "PSSA3.SA"],
    "Commodities": ["VALE3.SA", "PETR4.SA", "CSNA3.SA", "GGBR4.SA", "SUZB3.SA", "KLBN11.SA", "UNIP6.SA"],
    "Consumo/Saúde": ["ABEV3.SA", "RADL3.SA", "WEGE3.SA", "VIVT3.SA", "HYPE3.SA", "LREN3.SA", "MGLU3.SA", "ARZZ3.SA"],
    "Construção/Outros": ["CYRE3.SA", "EZTC3.SA", "MRVE3.SA", "B3SA3.SA", "HAPV3.SA", "RDOR3.SA"]
}

# --- FUNÇÃO DE CÁLCULO ---
@st.cache_data(ttl=3600) # Guarda os dados por 1 hora para não bloquear o IP
def carregar_dados():
    tickers = [t for s in setores_tickers.values() for t in s]
    dados = []
    
    progress_bar = st.progress(0)
    for i, acao in enumerate(tickers):
        try:
            t = yf.Ticker(acao)
            info = t.info
            preco = info.get('currentPrice') or info.get('regularMarketPrice') or 0
            if preco <= 0: continue

            lpa, vpa = info.get('trailingEps', 0), info.get('bookValue', 0)
            dy = info.get('dividendYield', 0) or 0
            dy_decimal = dy / 100 if dy > 1 else dy
            div_12m = preco * dy_decimal

            t_graham = (22.5 * lpa * vpa) ** 0.5 if (lpa > 0 and vpa > 0) else 0
            t_bazin = div_12m / 0.06 if div_12m > 0 else 0
            t_gordon = div_12m / 0.07 if div_12m > 0 else 0

            dados.append({
                "Ativo": acao.replace(".SA", ""),
                "Preço": preco,
                "Teto Graham": t_graham,
                "Teto Bazin": t_bazin,
                "Teto Gordon": t_gordon,
                "M. Graham %": ((t_graham - preco)/preco)*100 if t_graham > 0 else -100,
                "M. Bazin %": ((t_bazin - preco)/preco)*100 if t_bazin > 0 else -100,
                "M. Gordon %": ((t_gordon - preco)/preco)*100 if t_gordon > 0 else -100,
                "DY %": dy_decimal * 100
            })
            time.sleep(0.1)
        except: continue
        progress_bar.progress((i + 1) / len(tickers))
    
    df = pd.DataFrame(dados)
    def get_s(a):
        for s, l in setores_tickers.items():
            if f"{a}.SA" in l: return s
    df['Setor'] = df['Ativo'].apply(get_s)
    return df

# --- INTERFACE DO APP ---
df_original = carregar_dados()

# Barra Lateral - Filtros
st.sidebar.header("Filtros")
setores_selecionados = st.sidebar.multiselect("Selecione os Setores:", 
                                             options=df_original['Setor'].unique(), 
                                             default=df_original['Setor'].unique())

# Filtro de Recomendação
def classificar(row):
    verdes = sum([row['M. Graham %'] > 0, row['M. Bazin %'] > 0, row['M. Gordon %'] > 0])
    if verdes == 3: return "🟢 COMPRA FORTE"
    if verdes == 2: return "🟡 EM ANÁLISE"
    return "🔴 AGUARDAR"

df_original['RECOMENDAÇÃO'] = df_original.apply(classificar, axis=1)
recom_selecionadas = st.sidebar.multiselect("Status:", 
                                            options=df_original['RECOMENDAÇÃO'].unique(), 
                                            default=df_original['RECOMENDAÇÃO'].unique())

# Aplicação dos Filtros
df_filtrado = df_original[
    (df_original['Setor'].isin(setores_selecionados)) & 
    (df_original['RECOMENDAÇÃO'].isin(recom_selecionadas))
]

# Exibição
st.metric("Ações Encontradas", len(df_filtrado))
st.dataframe(df_filtrado.style.format({
    "Preço": "R$ {:.2f}", "Teto Graham": "R$ {:.2f}", "Teto Bazin": "R$ {:.2f}", 
    "Teto Gordon": "R$ {:.2f}", "DY %": "{:.2f}%", "M. Bazin %": "{:.1f}%"
}), use_container_width=True)

# Exportação
st.download_button("Baixar Excel", df_filtrado.to_csv().encode('utf-8'), "analise_b3.csv", "text/csv")