"""Universo de activos y parámetros. Horizonte: largo plazo (velas diarias, 5 años)."""

WATCHLIST = {
    "etf": ["VOO", "QQQ"],
    "acciones": ["AAPL", "MSFT", "GOOGL", "NVDA", "AMZN"],
    # HYPE tiene poco historial en Yahoo; si no hay datos suficientes se omite con aviso.
    "cripto": ["BTC-USD", "ETH-USD", "SOL-USD", "HYPE32196-USD"],
    # Mercado colombiano (BVC, precios en COP) y ADRs en EE. UU.
    "colombia": ["ICOLCAP.CL", "ECOPETROL.CL", "GEB.CL", "ISA.CL", "GRUPOSURA.CL", "PFGRUPSURA.CL", "PFDAVVNDA.CL", "CEMARGOS.CL",
                 "NUTRESA.CL", "GRUPOARGOS.CL", "CELSIA.CL", "CIB"],
    # Diversificadores en USD: oro, mercados emergentes, internacional, dividendos, inmobiliario, bonos
    "diversificadores": ["GLD", "VWO", "VXUS", "SCHD", "VNQ", "IEF", "SHY"],
}
LABELS = {"etf": "ETF EE.UU.", "acciones": "Acciones EE.UU.", "cripto": "Cripto", "colombia": "Colombia",
          "diversificadores": "Diversificadores"}

PERIOD = "5y"
MIN_BARS = 220  # necesario para la SMA200

# Umbrales de la puntuación
RSI_PULLBACK = 45
RSI_OVERHEATED = 75
BUY_SCORE = 4
AVOID_SCORE = 0

# --- Regla de tendencia con margen (histéresis) ---
BAND = 0.03            # entra sobre SMA200*(1+BAND), sale bajo SMA200*(1-BAND)
RISK_PER_POSITION = 0.01   # pérdida máxima aceptada por posición, como % del portafolio
MAX_WEIGHT = {"normal": 0.10, "crypto": 0.05}  # tope por posición
CRYPTO = {"BTC-USD", "ETH-USD", "SOL-USD", "HYPE32196-USD"}
MARKET_PROXY = "SPY"   # si está bajo su SMA200, se frena la compra de acciones/ETFs

MARKET_PROXY_COP = "ICOLCAP.CL"  # filtro de mercado para activos de la BVC

# --- Realismo del backtest (costo por operación, un lado) ---
COST_SIDE = {"normal": 0.001, "cop": 0.003, "crypto": 0.003}
TAX_SCENARIOS = {"sin impuesto": 0.0, "15% (ganancia ocasional, >2 años)": 0.15, "35% (renta ordinaria, <2 años)": 0.35}
