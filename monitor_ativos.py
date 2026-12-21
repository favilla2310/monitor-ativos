import os
import urllib.parse
import requests
import yfinance as yf

PHONE = os.environ.get("WHATSAPP_PHONE")
API_KEY = os.environ.get("WHATSAPP_APIKEY")

ATIVOS = {
    "S&P 500 Fut (CME)": "ES=F",
    "SOJA Fut (CME)": "ZS=F",
    "MILHO FUT CME": "ZC=F",
    "Petróleo WTI (CME)": "CL=F",
    "Ouro Fut (CME)": "GC=F",
    "Dólar / Real (Forex)": "BRL=X",
    "INDICE Dólar DX (Forex)": "DX-Y.NYB",
    "JUROS EUA 10 ANOS": "^TNX",
     }


def obter_cotacoes():
  linhas = ["📊 *Resumo de Mercado (Hora em Hora)*\n"]

  for nome, ticker in ATIVOS.items():
    try:
      ativo = yf.Ticker(ticker)
      hist = ativo.history(period="2d")

      if len(hist) >= 2:
        fechamento_anterior = hist["Close"].iloc[-2]
        preco_atual = hist["Close"].iloc[-1]
        variacao = (
            (preco_atual - fechamento_anterior) / fechamento_anterior
        ) * 100
        sinal = "🟢 +" if variacao >= 0 else "🔴 "
        linhas.append(
            f"*{nome}*: {preco_atual:,.2f} ({sinal}{variacao:.2f}%)"
        )
      elif len(hist) == 1:
        preco_atual = hist["Close"].iloc[-1]
        linhas.append(f"*{nome}*: {preco_atual:,.2f}")
    except Exception:
      linhas.append(f"*{nome}*: Erro ao buscar")

  return "\n".join(linhas)


def enviar_whatsapp(mensagem):
  if not PHONE or not API_KEY:
    print("Erro: Credenciais do WhatsApp não configuradas.")
    return

  texto_codificado = urllib.parse.quote(mensagem)
  base_url = "https://api.callmebot.com/whatsapp.php"
  url = f"{base_url}?phone={PHONE}&text={texto_codificado}&apikey={API_KEY}"

  resposta = requests.get(url)
  print(f"Status envio WhatsApp: {resposta.status_code}")


if __name__ == "__main__":
  relatorio = obter_cotacoes()
  print(relatorio)
  enviar_whatsapp(relatorio)
