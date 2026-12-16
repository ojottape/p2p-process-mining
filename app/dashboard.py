"""Painel do processo de compras (P2P).

Rodar:
    uv run streamlit run app/dashboard.py
"""

import tempfile
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

from p2p import pt, viz
from p2p.cases import case_table
from p2p.conformance import RULES
from p2p.load import EVENTS_PARQUET, connect

BLUE = "#257de0"  # one series: one color
GRAY = "#b4b4b0"  # the baseline we compare against
TEXT = "#191919"

st.set_page_config(page_title="Compras · do pedido ao pagamento", layout="wide")
st.markdown(
    """
    <style>
      .block-container {padding-top: 2rem; max-width: 1180px;}
      h1 {font-size: 1.6rem !important; font-weight: 600 !important;}
      h3 {font-size: 1.15rem !important; font-weight: 600 !important; margin-top: 1.5rem;}
      [data-testid="stMetricValue"] {font-size: 1.7rem;}
      .nota {color: #666; font-size: 0.9rem; margin: -0.6rem 0 0.8rem;}
    </style>
    """,
    unsafe_allow_html=True,
)


@st.cache_data(show_spinner="Carregando os dados...")
def load_cases() -> pd.DataFrame:
    cases = case_table(connect())
    cases["tipo"] = cases["item_category"].map(pt.CATEGORIES)
    cases["mes"] = cases["po"].dt.strftime("%Y-%m")
    return cases


@st.cache_data(show_spinner="Desenhando o mapa...")
def process_map(case_ids: tuple[str, ...], kind: str) -> bytes:
    con = connect()
    con.register("selected", pd.DataFrame({"case_id": case_ids}))
    events = con.sql(f"""
        SELECT e.case_id, e.activity, e.ts
        FROM events e JOIN selected USING (case_id)
        WHERE e.activity NOT IN {viz.VENDOR_ACTIVITIES}
    """).df()
    events["activity"] = events["activity"].map(pt.activity)
    log = viz.to_pm4py(events)
    draw = viz.save_frequency_map if kind == "Quantidade" else viz.save_performance_map
    with tempfile.TemporaryDirectory() as tmp:
        return draw(log, Path(tmp) / "mapa.png").read_bytes()


def pct(value: float) -> str:
    return f"{100 * value:.1f}%".replace(".", ",")


def num(value: float) -> str:
    return f"{value:,.0f}".replace(",", ".")


def bar_column(title: str):
    """Percentage shown as a small bar plus the number, one decimal."""
    return st.column_config.ProgressColumn(title, format="%.1f%%", min_value=0, max_value=100)


def table_height(rows: int) -> int:
    """Show every row, so the table does not scroll inside the page."""
    return 35 * (rows + 1) + 3


def note(text: str) -> None:
    st.markdown(f"<p class='nota'>{text}</p>", unsafe_allow_html=True)


def hbar(data: pd.DataFrame, label: str, value: str, unit: str, highlight: str | None = None):
    """Horizontal bars in the given order, with the value written at the end of each bar."""
    base = alt.Chart(data).encode(
        y=alt.Y(f"{label}:N", sort=None, title=None, axis=alt.Axis(labelLimit=280)),
        x=alt.X(f"{value}:Q", title=None, axis=None),
        tooltip=[alt.Tooltip(f"{label}:N", title=" "), alt.Tooltip(f"{value}:Q", title=unit)],
    )
    color = (
        alt.condition(alt.datum[label] == highlight, alt.value(GRAY), alt.value(BLUE))
        if highlight
        else alt.value(BLUE)
    )
    bars = base.mark_bar(height=18, cornerRadiusEnd=4).encode(color=color)
    text = base.mark_text(align="left", dx=6, color=TEXT, fontSize=13).encode(
        text=alt.Text(f"{value}:Q", format=".0f")
    )
    return (
        (bars + text)
        .properties(height=alt.Step(30))
        .configure_view(stroke=None)
        .configure_axis(labelColor=TEXT, labelFontSize=13, domain=False, ticks=False, grid=False)
    )


if not EVENTS_PARQUET.exists():
    st.error("Sem dados. Rode `uv run python scripts/download.py` e `uv run python -m p2p.load`.")
    st.stop()

cases = load_cases()

# ---- Cabeçalho e filtros (uma linha, acima de tudo) ----------------------------------
st.title("Compras · do pedido ao pagamento")
note(
    "Itens de pedido de 2018 de uma multinacional, reconstruídos a partir dos registros do SAP. "
    "Dados públicos e anônimos "
    "(<a href='https://doi.org/10.4121/uuid:d06aff4b-79f0-45e6-8ec8-e19730c248f1'>BPI 2019</a>)."
)

months = sorted(cases["mes"].dropna().unique())
f1, f2, f3 = st.columns([2, 1.3, 1.3])
MONTHS_PT = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"]
start, end = f1.select_slider(
    "Pedidos criados entre",
    options=months,
    value=(months[0], months[-1]),
    format_func=lambda m: f"{MONTHS_PT[int(m[5:]) - 1]}/{m[2:4]}",
)
tipo = f2.selectbox("Tipo de compra", ["Todos"] + list(pt.CATEGORIES.values()))
area = f3.selectbox("Área de compra", ["Todas"] + sorted(cases["spend_area"].unique()))

view = cases[cases["mes"].between(start, end)]
if tipo != "Todos":
    view = view[view["tipo"] == tipo]
if area != "Todas":
    view = view[view["spend_area"] == area]

if view.empty:
    st.warning("Nenhum item com esses filtros.")
    st.stop()

paid = view.dropna(subset=["days_po_to_clear"])

# ---- Números principais --------------------------------------------------------------
st.divider()
k1, k2, k3, k4 = st.columns(4)
k1.metric("Itens de pedido", num(len(view)))
k2.metric(
    "Do pedido ao pagamento",
    f"{paid['days_po_to_clear'].median():.0f} dias" if len(paid) else "—",
    help="Mediana dos itens já pagos.",
)
k3.metric(
    "Fatura bloqueada",
    pct(view["payment_block"].mean()),
    help="Itens em que a fatura ficou bloqueada para pagamento.",
)
k4.metric(
    "Quebram uma regra",
    pct(view["any_violation"].mean()),
    help="Pelo menos uma das 6 regras do 3 vias (pedido × entrada × fatura).",
)

# ---- 1. O que atrasa -----------------------------------------------------------------
situation = (
    paid["payment_block"].map({True: "b", False: ""})
    + paid["order_changed"].map({True: "m", False: ""})
).map({"": "Sem problemas", "b": "Fatura bloqueada", "m": "Pedido alterado", "bm": "Os dois"})
days = paid.groupby(situation)["days_po_to_clear"].median()
order = ["Sem problemas", "Fatura bloqueada", "Pedido alterado", "Os dois"]
days = days.reindex([o for o in order if o in days.index])

st.subheader("O que atrasa o pagamento")
if "Sem problemas" in days.index and len(days) > 1:
    extra = days.drop("Sem problemas").max() - days["Sem problemas"]
    note(
        f"Um item sem problemas é pago em {days['Sem problemas']:.0f} dias. "
        f"Fatura bloqueada e pedido alterado somam até {extra:.0f} dias a mais. "
        "É aqui que está o ganho."
    )
if days.empty:
    note("Nenhum item pago neste recorte (consignação não tem fatura por item).")
else:
    chart_data = days.round(0).rename("dias").rename_axis("situação").reset_index()
    st.altair_chart(
        hbar(chart_data, "situação", "dias", "dias (mediana)", highlight="Sem problemas"),
        width="stretch",
    )

# ---- 2. Onde acontece ----------------------------------------------------------------
st.subheader("Onde acontece")
by_area = (
    view.groupby("spend_area")
    .agg(
        itens=("case_id", "count"),
        bloqueio=("payment_block", "mean"),
        alterado=("order_changed", "mean"),
        regra=("any_violation", "mean"),
    )
    .query("itens >= 300")
    .sort_values("itens", ascending=False)
)
if len(by_area) > 1:
    worst = by_area["bloqueio"].idxmax()
    note(
        f"{worst} tem a maior taxa de fatura bloqueada ({pct(by_area.loc[worst, 'bloqueio'])}). "
        "Áreas grandes e com taxa alta são onde uma melhoria rende mais."
    )
area_table = by_area.rename_axis("Área").reset_index()
area_table[["bloqueio", "alterado", "regra"]] *= 100
st.dataframe(
    area_table,
    hide_index=True,
    width="stretch",
    height=table_height(len(area_table)),
    column_config={
        "itens": st.column_config.NumberColumn("Itens", format="localized"),
        "bloqueio": bar_column("Fatura bloqueada"),
        "alterado": bar_column("Pedido alterado"),
        "regra": bar_column("Quebra uma regra"),
    },
)

# ---- 3. Quem quebra as regras --------------------------------------------------------
st.subheader("Quem quebra as regras")
vendors = (
    view.groupby("vendor")
    .agg(itens=("case_id", "count"), problemas=("any_violation", "sum"))
    .query("problemas > 0")
    .sort_values("problemas", ascending=False)
)
if vendors.empty:
    note("Nenhum item quebra as regras com esses filtros.")
else:
    top10 = vendors["problemas"].head(10).sum() / vendors["problemas"].sum()
    note(
        f"{num(vendors['problemas'].sum())} itens com problema. Os 10 primeiros fornecedores "
        f"respondem por {pct(top10)} deles: poucas conversas resolvem boa parte."
    )
    left, right = st.columns([1.1, 1])
    rules = pd.DataFrame(
        {
            "regra": [pt.RULES[r.code][0] for r in RULES],
            "itens": [int(view[r.code].sum()) for r in RULES],
        }
    ).query("itens > 0")
    with left:
        st.markdown("**Por regra**")
        st.altair_chart(hbar(rules, "regra", "itens", "itens"), width="stretch")
    with right:
        st.markdown("**Por fornecedor**")
        vendors["parte"] = 100 * vendors["problemas"] / vendors["itens"]
        st.dataframe(
            vendors.head(10).rename_axis("Fornecedor").reset_index(),
            hide_index=True,
            width="stretch",
            height=table_height(min(10, len(vendors))),
            column_config={
                "itens": st.column_config.NumberColumn("Itens", format="localized"),
                "problemas": st.column_config.NumberColumn("Com problema", format="localized"),
                "parte": bar_column("% dos itens dele"),
            },
        )

    with st.expander("Lista de itens para revisar"):
        codes = [r.code for r in RULES if view[r.code].any()]
        chosen = st.selectbox("Regra", codes, format_func=lambda c: pt.RULES[c][0])
        note(pt.RULES[chosen][1])
        review = view.loc[
            view[chosen], ["case_id", "vendor", "spend_area", "tipo", "po_value_eur", "po"]
        ].sort_values("po_value_eur", ascending=False)
        review.columns = ["Item", "Fornecedor", "Área", "Tipo", "Valor (€)", "Data do pedido"]
        st.dataframe(review, hide_index=True, width="stretch", height=300)
        st.download_button(
            "Baixar CSV",
            review.to_csv(index=False, sep=";", decimal=",").encode("utf-8-sig"),
            file_name=f"itens_{chosen}.csv",
            mime="text/csv",
        )

# ---- 4. Mapa -------------------------------------------------------------------------
st.subheader("Como o processo anda")
note(
    "Cada caixa é uma etapa e cada seta, o que veio logo depois. "
    "O caminho ideal é: criar pedido, entrada de mercadoria, lançar fatura, pagar."
)
kind = st.segmented_control("Nas setas", ["Quantidade", "Tempo"], default="Quantidade")
if st.toggle("Mostrar mapa", value=False, help="Leva alguns segundos para desenhar."):
    sample = view["case_id"]
    if len(sample) > 60_000:
        sample = sample.sample(60_000, random_state=0)
    st.image(process_map(tuple(sorted(sample)), kind or "Quantidade"), width=820)
