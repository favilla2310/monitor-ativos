def verificar_alvos():
  alertas = []
  arquivo_controle = "ultimo_alerta.txt"
  ja_disparado = ""

  if os.path.exists(arquivo_controle):
    with open(arquivo_controle, "r") as f:
      ja_disparado = f.read().strip()

  for ticker, regra in ALVOS.items():
    try:
      hist = yf.Ticker(ticker).history(period="1d")
      if hist.empty:
        continue

      preco = hist["Close"].iloc[-1]
      nome = regra["nome"]
      alvo = regra["alvo"]
      chave_alerta = f"{ticker}:{alvo}"

      if preco <= alvo:
        if ja_disparado != chave_alerta:
          alertas.append(
              f"🚨 *ALVO ATINGIDO (AVISO ÚNICO) - {nome}*\n"
              f"Preço atual: *{preco:,.2f}* (Alvo definido: {alvo:,.2f})"
          )
          with open(arquivo_controle, "w") as f:
            f.write(chave_alerta)
        else:
          print(f"Alvo {alvo} já disparado anteriormente. Silencioso.")
    except Exception:
      pass

  return alertas
from datetime import datetime
import os
import urllib.parse
import requests
import yfinance as yf

PHONE = os.environ.get("WHATSAPP_PHONE")
API_KEY = os.environ.get("WHATSAPP_APIKEY")

# 1. Lista para o resumo padrão de hora em hora
ATIVOS = {
    "Soja Mai/27 (CME)": "ZSK27.CBT",
    "S&P 500 Fut (CME)": "ES=F",
    "MILHO MAI/27 (CME)": "ZCK27.CBT",
    "Nasdaq Composite": "^IXIC",
    "Petróleo WTI (CME)": "CL=F",
    "Ouro Fut (CME)": "GC=F",
    "Dólar / Real (Forex)": "BRL=X",
    "Indice Dólar DX (Forex)": "DX-Y.NYB",
    "Juros EUA 10 Anos (CBOE)": "^TNX",
}

# 2. Alvo exato da Soja Maio/2027 em 1294.0 (sem margem de variação)
ALVOS = {
    "ZSK27.CBT": {
        "nome": "Soja Mai/27 (ZSK2027)",
        "alvo": 1294.0,
    },
}


def verificar_alvos():
  alertas = []

  for ticker, regra in ALVOS.items():
    try:
      hist = yf.Ticker(ticker).history(period="1d")
      if hist.empty:
        continue

      preco = hist["Close"].iloc[-1]
      nome = regra["nome"]
      alvo = regra["alvo"]

      if preco <= alvo:
        alertas.append(
            f"🚨 *ALVO ATINGIDO - {nome}*\n"
            f"Preço atual: *{preco:,.2f}* (Alvo definido: {alvo:,.2f})"
        )
    except Exception:
      pass

  return alertas



def obter_cotacoes():
  linhas = ["📊 *Resumo de Mercado (Hora em Hora)*\n"]

  for nome, ticker in ATIVOS.items():
    try:
      hist = yf.Ticker(ticker).history(period="2d")
      if len(hist) >= 2:
        anterior = hist["Close"].iloc[-2]
        atual = hist["Close"].iloc[-1]
        var = ((atual - anterior) / anterior) * 100
        sinal = "🟢 +" if var >= 0 else "🔴 "
        linhas.append(f"*{nome}*: {atual:,.2f} ({sinal}{var:.2f}%)")
      elif len(hist) == 1:
        atual = hist["Close"].iloc[-1]
        linhas.append(f"*{nome}*: {atual:,.2f}")
    except Exception:
      linhas.append(f"*{nome}*: Erro ao buscar")

  return "\n".join(linhas)


def enviar_whatsapp(mensagem):
  if not PHONE or not API_KEY:
    print("Erro: Credenciais do WhatsApp não configuradas.")
    return

  texto_codificado = urllib.parse.quote(mensagem)
  base_url = "https://" + "api." + "callmebot.com" + "/whatsapp.php"

  url = f"{base_url}?phone={PHONE}&text={texto_codificado}&apikey={API_KEY}"

  resposta = requests.get(url)
  print(f"Status envio WhatsApp: {resposta.status_code}")


if __name__ == "__main__":
  alertas_disparados = verificar_alvos()
  minuto_atual = datetime.now().minute
  evento_manual = os.environ.get("GITHUB_EVENT_NAME") == "workflow_dispatch"

  # Envia o resumo completo apenas na primeira checagem da hora (minuto < 15) ou no teste manual
  enviar_resumo = (minuto_atual < 15) or evento_manual

  if alertas_disparados and enviar_resumo:
    resumo = obter_cotacoes()
    mensagem_final = "\n\n".join(alertas_disparados) + "\n\n---\n\n" + resumo
    enviar_whatsapp(mensagem_final)
  elif alertas_disparados:
    mensagem_final = "\n\n".join(alertas_disparados)
    enviar_whatsapp(mensagem_final)
  elif enviar_resumo:
    resumo = obter_cotacoes()
    enviar_whatsapp(resumo)
  else:
    print("Checagem de 15 min: Soja fora da faixa de 1289 (+-0.25%). Silencioso.")
