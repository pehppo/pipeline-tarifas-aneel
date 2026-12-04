"""Formatação de números no padrão brasileiro, usada nos gráficos e no relatório."""


def brl(valor: float, casas: int = 2) -> str:
    """0.7758 -> 'R$ 0,78' | 1234.5 -> 'R$ 1.234,50'"""
    texto = f"R$ {valor:,.{casas}f}"   # formato americano: R$ 1,234.50
    return texto.replace(",", "X").replace(".", ",").replace("X", ".")


def pct(valor: float, casas: int = 1) -> str:
    """0.0885 -> '+8,9%'"""
    return f"{valor * 100:+.{casas}f}%".replace(".", ",").replace("-", "−")


def num(valor: float, casas: int = 1) -> str:
    """14.0 -> '14,0' (sem sinal; usado em frases como 'caiu 14,0%')"""
    return f"{valor:.{casas}f}".replace(".", ",")
