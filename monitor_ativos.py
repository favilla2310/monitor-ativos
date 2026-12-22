from datetime import datetime
import json
import os
import urllib.parse
import requests
import yfinance as yf

PHONE = os.environ.get("WHATSAPP_PHONE")
API_KEY = os.environ.get("WHATSAPP_APIKEY")
ARQUIVO_ESTADO = "estado_alertas.json"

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

# 2. Alvos da Soja Maio/2027 (ZSK27.CBT) - disparo único independente por alvo
ALVOS = [
    {
        "ticker": "ZSK27.CBT",
        "nome": "Soja Mai/27 (ZSK2027) - Queda",
        "alvo": 1276.0,
        "direcao": "abaixo",  # dispara quando mínima <= 1272.0
    },
    {
        "ticker": "ZSK27.CBT",
        "nome": "Soja Mai/27 (ZSK2027) - Alta",
        "alvo": 1304.0,
        "direcao": "acima",   # dispara quando máxima >= 1304.0
    },
]


def carregar_estado():
  if os.path.exists(ARQUIVO_ESTADO):
    try:
      with open(ARQUIVO_ESTADO, "r", encoding="utf-8") as f:
        return json.load(f)
    except Exception:
      return {}
  return {}


def salvar_estado(estado):
  with open(ARQUIVO_ESTADO, "w", encoding="utf-8") as f:
    json.dump(estado, f, indent=2)


def verificar_alvos():
  alertas = []
  estado = carregar_estado()
  estado_alterado = False

  for regra in ALVOS:
    try:
      ticker = regra["ticker"]
      # Busca velas de 1 minuto do dia para capturar mínimas e máximas recentes
      hist = yf.Ticker(ticker).history(period="1d", interval="1m")

      if not hist.empty:
        ultimos_candles = hist.tail(30)
        minima_recente = ultimos_candles["Low"].min()
        maxima_recente = ultimos_candles["High"].max()
        preco_atual = ultimos_candles["Close"].iloc[-1]
      else:
        # Plano B caso o feed intradiário esteja vazio na pausa do pregão
        hist_dia = yf.Ticker(ticker).history(period="1d")
        if hist_dia.empty:
          continue
        minima_recente = hist_dia["Close"].iloc[-1]
        maxima_recente = hist_dia["Close"].iloc[-1]
        preco_atual = hist_dia["Close"].iloc[-1]

      nome = regra["nome"]
      alvo = regra["alvo"]
      direcao = regra["direcao"]
      chave_alerta = f"{ticker}_{direcao}_{alvo}"
      ja_avisado = estado.get(chave_alerta, False)

      atingiu = (minima_recente <= alvo) if direcao == "abaixo" else (maxima_recente >= alvo)
      preco_tocou = minima_recente if direcao == "abaixo" else maxima_recente

      if atingiu:
        if not ja_avisado:
          alertas.append(
              f"🚨 *ALVO ATINGIDO (AVISO ÚNICO) - {nome}*\n"
              f"Extremo atingido: *{preco_tocou:,.2f}* | Atual: *{preco_atual:,.2f}* (Alvo: {alvo:,.2f})"
          )
          estado[chave_alerta] = True
          estado_alterado = True
        else:
          print(f"Alvo {direcao} {alvo} já disparado anteriormente. Silencioso.")
    except Exception:
      pass

  if estado_alterado or not os.path.exists(ARQUIVO_ESTADO):
    salvar_estado(estado)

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
    print("Checagem de 15 min: Sem novos alertas para disparar. Silencioso.")
