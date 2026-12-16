"""Painel do processo de compras (P2P).

Rodar:
    uv run streamlit run app/dashboard.py
"""

import html
import tempfile
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

from p2p import pt, viz
from p2p.cases import case_table
from p2p.conformance import RULES
from p2p.load import EVENTS_PARQUET, connect

AUTHOR = "jpfinatto"
DATA_URL = "https://doi.org/10.4121/uuid:d06aff4b-79f0-45e6-8ec8-e19730c248f1"

# Colors: one blue for the data, gray for the baseline, text inks for labels
BLUE = "#257de0"
GRAY = "#aab2bd"
INK = "#1b2430"
INK_2 = "#5b6573"
GRID = "#e6e9ee"

AREA_PT = {"(blank)": "(sem área)", "Spend Area Unidentified": "Área não identificada"}
MONTHS_PT = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"]

st.set_page_config(page_title="Compras · do pedido ao pagamento", layout="wide")

CSS = """
<style>
  .block-container {padding-top: 1.2rem; padding-bottom: 3rem; max-width: 1240px;}
  /* cards: bordered containers on a white surface */
  [data-testid="stLayoutWrapper"] > [data-testid="stVerticalBlock"] {background: #ffffff;}
  .hero {background: #14213d; color: #fff; border-radius: 0.8rem; padding: 1.4rem 1.6rem;
         margin-bottom: 1rem; position: relative; overflow: hidden;}
  .hero h1 {color: #fff; font-size: 1.55rem; font-weight: 650; margin: 0 0 .3rem; padding: 0;}
  .hero p {color: #c8d1de; margin: 0; font-size: .95rem;}
  .hero a {color: #9cc7ff;}
  .hero .tag {position: absolute; right: 1.4rem; top: 1.2rem; color: #9fb0c8;
              font-size: .8rem; letter-spacing: .08em;}
  .kpi {background: #fff; border: 1px solid #dde2e8; border-radius: .7rem;
        padding: .9rem 1rem; height: 100%;}
  .kpi .label {color: #5b6573; font-size: .85rem;}
  .kpi .value {color: #1b2430; font-size: 1.75rem; font-weight: 650; line-height: 1.25;}
  .kpi .ctx {color: #5b6573; font-size: .8rem;}
  .kpi.accent {border-left: 4px solid #257de0;}
  .sec {font-size: 1.05rem; font-weight: 650; color: #1b2430; margin: 0 0 .15rem;}
  .why {color: #5b6573; font-size: .9rem; margin: 0 0 .6rem;}
  .why b {color: #1b2430;}
  .foot {color: #8a94a3; font-size: .8rem; text-align: center; margin-top: 1.5rem;}
  /* watermark: fixed, behind content, never blocks clicks */
  .wm {position: fixed; inset: 0; pointer-events: none; z-index: 0;
       display: flex; align-items: center; justify-content: center;}
  .wm span {font-size: 9rem; font-weight: 800; color: #14213d; opacity: .035;
            transform: rotate(-24deg); letter-spacing: .05em; user-select: none;}
  .wm-corner {position: fixed; right: 14px; bottom: 10px; pointer-events: none; z-index: 1000;
              color: #14213d; opacity: .35; font-size: .8rem; font-weight: 600;}
</style>
"""


@st.cache_data(show_spinner="Carregando os dados...")
def load_cases() -> pd.DataFrame:
    cases = case_table(connect())
    cases["tipo"] = cases["item_category"].map(pt.CATEGORIES)
    cases["mes"] = cases["po"].dt.strftime("%Y-%m")
    cases["spend_area"] = cases["spend_area"].replace(AREA_PT)
    # Consignment items have no invoice: leave them out of the blocked-invoice rate
    cases["bloq"] = cases["payment_block"].astype(float).where(cases["tipo"] != "Consignação")
    return cases


@st.cache_data
def complete_months() -> list[str]:
    """Months where at least half the items were already paid when the log was cut.

    Later months look faster and cleaner only because their slow items are still open.
    """
    cases = load_cases()
    share = cases.assign(pago=cases["days_po_to_clear"].notna()).groupby("mes")["pago"].mean()
    return sorted(share[share >= 0.5].index)


@st.cache_data(show_spinner="Desenhando o mapa...", max_entries=20)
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


# ---- Small helpers -------------------------------------------------------------------
def pct(value: float) -> str:
    if pd.isna(value):
        return "—"
    if 0 < value < 0.0005:
        return "menos de 0,1%"
    return f"{100 * value:.1f}%".replace(".", ",")


def days_txt(value: float) -> str:
    n = round(value)
    return f"{n} dia" if n == 1 else f"{n} dias"


def num(value: float) -> str:
    return f"{value:,.0f}".replace(",", ".")


def month_label(m: str) -> str:
    return f"{MONTHS_PT[int(m[5:]) - 1]}/{m[2:4]}"


def esc(value) -> str:
    """Escape anything that comes from the data before it goes into HTML."""
    return html.escape(str(value))


def kpi(col, label: str, value: str, ctx: str, accent: bool = False) -> None:
    css = "kpi accent" if accent else "kpi"
    col.markdown(
        f"<div class='{css}'><div class='label'>{label}</div>"
        f"<div class='value'>{value}</div><div class='ctx'>{ctx}</div></div>",
        unsafe_allow_html=True,
    )


def section(title: str, why: str) -> None:
    """Section title plus one line saying what the reader gets from it."""
    st.markdown(f"<p class='sec'>{title}</p><p class='why'>{why}</p>", unsafe_allow_html=True)


def bar_column(title: str):
    return st.column_config.ProgressColumn(title, format="%.0f%%", min_value=0, max_value=100)


def table_height(rows: int) -> int:
    return 35 * (rows + 1) + 3


def styled(chart: alt.Chart) -> alt.Chart:
    return (
        chart.configure(font="Source Sans Pro, sans-serif", background="transparent")
        .configure_view(stroke=None)
        .configure_axis(
            labelColor=INK, labelFontSize=12, titleColor=INK_2, titleFontSize=12,
            titleFontWeight="normal", domain=False, ticks=False, gridColor=GRID,
        )
    )  # fmt: skip


def hbar(data: pd.DataFrame, label: str, value: str, unit: str, highlight: str | None = None):
    """Horizontal bars in the given order, value written at the end of each bar."""
    data = data.assign(rotulo=data[value].map(num))  # pt-BR thousands: 3.621
    base = alt.Chart(data).encode(
        y=alt.Y(f"{label}:N", sort=None, title=None, axis=alt.Axis(labelLimit=260, grid=False)),
        x=alt.X(f"{value}:Q", title=None, axis=None, scale=alt.Scale(nice=False)),
        tooltip=[alt.Tooltip(f"{label}:N", title=" "), alt.Tooltip("rotulo:N", title=unit)],
    )
    color = (
        alt.condition(alt.datum[label] == highlight, alt.value(GRAY), alt.value(BLUE))
        if highlight
        else alt.value(BLUE)
    )
    bars = base.mark_bar(height=20, cornerRadiusEnd=4).encode(color=color)
    text = base.mark_text(align="left", dx=6, color=INK, fontSize=13, fontWeight=600).encode(
        text="rotulo:N"
    )
    return styled((bars + text).properties(height=alt.Step(34)))


def trend(data: pd.DataFrame) -> alt.Chart:
    """Monthly share of blocked invoices: 2px line, hover rule and tooltip."""
    x = alt.X("mês:N", sort=None, title=None, axis=alt.Axis(labelAngle=0, grid=False))
    y = alt.Y(
        "bloqueadas:Q", title="% de faturas bloqueadas",
        axis=alt.Axis(format=".0f", tickCount=4), scale=alt.Scale(zero=True),
    )  # fmt: skip
    hover = alt.selection_point(fields=["mês"], nearest=True, on="pointerover", empty=False)
    line = alt.Chart(data).mark_line(color=BLUE, strokeWidth=2).encode(x=x, y=y)
    points = (
        alt.Chart(data)
        .mark_circle(size=70, color=BLUE, stroke="white", strokeWidth=2)
        .encode(
            x=x,
            y=y,
            opacity=alt.condition(hover, alt.value(1), alt.value(0)),
            tooltip=[
                alt.Tooltip("mês:N", title="Mês"),
                alt.Tooltip("pct_txt:N", title="Faturas bloqueadas"),
                alt.Tooltip("itens_txt:N", title="Itens"),
            ],
        )
        .add_params(hover)
    )
    rule = alt.Chart(data).mark_rule(color=GRAY).encode(x=x).transform_filter(hover)
    return styled((line + rule + points).properties(height=230))


# ---- Page ----------------------------------------------------------------------------
st.markdown(CSS, unsafe_allow_html=True)
st.markdown(
    f"<div class='wm'><span>{AUTHOR}</span></div><div class='wm-corner'>{AUTHOR}</div>",
    unsafe_allow_html=True,
)

if not EVENTS_PARQUET.exists():
    st.error("Sem dados. Rode `uv run python scripts/download.py` e `uv run python -m p2p.load`.")
    st.stop()

cases = load_cases()

st.markdown(
    f"""<div class='hero'><span class='tag'>{AUTHOR.upper()}</span>
    <h1>Compras · do pedido ao pagamento</h1>
    <p>Onde o processo de compras perde tempo e quem quebra as regras de conferência (pedido × entrada × fatura).
    251 mil itens de pedido de 2018, reconstruídos dos registros do SAP
    (<a href='{DATA_URL}' target='_blank' rel='noopener noreferrer'>dados públicos e anônimos</a>).</p>
    </div>""",
    unsafe_allow_html=True,
)

# ---- Filters: one row, above everything they scope -----------------------------------
months = sorted(cases["mes"].dropna().unique())
with st.container(border=True):
    f1, f2, f3, f4 = st.columns([2.2, 1.5, 1.5, 0.7], vertical_alignment="bottom")
    start, end = f1.select_slider(
        "Pedidos criados entre",
        options=months,
        value=(months[0], months[-1]),
        format_func=month_label,
        key="periodo",
    )
    tipo = f2.selectbox("Tipo de compra", ["Todos"] + list(pt.CATEGORIES.values()), key="tipo")
    area = f3.selectbox(
        "Área de compra", ["Todas"] + sorted(cases["spend_area"].unique()), key="area"
    )

    def reset() -> None:
        for key in ("periodo", "tipo", "area"):
            st.session_state.pop(key, None)

    f4.button("Limpar", on_click=reset, width="stretch")

view = cases[cases["mes"].between(start, end)]
if tipo != "Todos":
    view = view[view["tipo"] == tipo]
if area != "Todas":
    view = view[view["spend_area"] == area]

if view.empty:
    st.warning("Nenhum item com esses filtros. Clique em **Limpar** para voltar ao total.")
    st.stop()

complete = complete_months()
last_complete = month_label(complete[-1])
paid = view[view["mes"].isin(complete)].dropna(subset=["days_po_to_clear"])
clean = paid[~paid["payment_block"] & ~paid["order_changed"]]

# ---- KPIs ----------------------------------------------------------------------------
k1, k2, k3, k4 = st.columns(4)
kpi(k1, "Itens de pedido", num(len(view)), f"{pct(len(view) / len(cases))} do total")
kpi(
    k2,
    "Do pedido ao pagamento",
    days_txt(paid["days_po_to_clear"].median()) if len(paid) else "—",
    (
        f"mediana, pedidos até {last_complete} · sem problemas: "
        f"{days_txt(clean['days_po_to_clear'].median())}"
    )
    if len(clean)
    else f"sem itens pagos de pedidos até {last_complete}",
    accent=True,
)
kpi(
    k3,
    "Fatura bloqueada",
    pct(view["bloq"].mean()),
    "das faturas travaram no pagamento"
    if view["bloq"].notna().any()
    else "sem faturas neste recorte",
)
kpi(
    k4,
    "Quebram uma regra de conferência",
    pct(view["any_violation"].mean()),
    f"{num(view['any_violation'].sum())} itens para revisar",
)
st.write("")

# ---- Row 1: what delays payment + trend ----------------------------------------------
situation = (
    paid["payment_block"].map({True: "b", False: ""})
    + paid["order_changed"].map({True: "m", False: ""})
).map({"": "Sem problemas", "b": "Fatura bloqueada", "m": "Pedido alterado", "bm": "Os dois"})
days = paid.groupby(situation)["days_po_to_clear"].median()
order = ["Sem problemas", "Fatura bloqueada", "Pedido alterado", "Os dois"]
days = days.reindex([o for o in order if o in days.index])

left, right = st.columns([1.15, 1])
with left, st.container(border=True, height="stretch"):
    if "Sem problemas" in days.index and len(days) > 1:
        base = days["Sem problemas"]
        extra = round(days.drop("Sem problemas").max() - base)
        if extra > 0:
            why = (
                f"Sem problemas, o item é pago em <b>{days_txt(base)}</b>. "
                f"Bloqueio e mudança no pedido somam até <b>{days_txt(extra)} a mais</b>: "
                "é aí que está o ganho."
            )
        else:
            why = (
                f"Sem problemas, o item é pago em <b>{days_txt(base)}</b>. Neste recorte, "
                "bloqueio e mudança no pedido não atrasam o pagamento."
            )
    else:
        why = "Dias do pedido ao pagamento (mediana), por situação do item."
    section("O que atrasa o pagamento", why)
    if days.empty:
        st.caption(
            "Consignação não tem fatura por item."
            if view["bloq"].isna().all()
            else f"Nenhum item pago de pedidos até {last_complete} neste recorte."
        )
    else:
        data = days.round(0).rename("dias").rename_axis("situação").reset_index()
        st.altair_chart(
            hbar(data, "situação", "dias", "dias (mediana)", highlight="Sem problemas"),
            width="stretch",
        )

with right, st.container(border=True, height="stretch"):
    # Recent months would show a false drop (their items had not reached payment yet)
    invoiced = view[view["bloq"].notna()]
    monthly = (
        invoiced[invoiced["mes"].isin(complete)]
        .groupby("mes")
        .agg(itens=("case_id", "count"), bloqueadas=("bloq", "mean"))
        .query("itens >= 50")
    )
    monthly["pct_txt"] = monthly["bloqueadas"].map(pct)
    monthly["itens_txt"] = monthly["itens"].map(num)
    monthly["bloqueadas"] *= 100
    monthly = monthly.reset_index()
    monthly["mês"] = monthly.pop("mes").map(month_label)
    left_out = sorted(set(view["mes"]) - set(complete))
    if len(monthly) >= 2 and monthly["bloqueadas"].max() == 0:
        why = "Nenhuma fatura bloqueada nos meses deste recorte."
    elif len(monthly) >= 2:
        hi = monthly.loc[monthly["bloqueadas"].idxmax()]
        why = (
            f"O pior mês foi <b>{esc(hi['mês'])}</b>, com <b>{pct(hi['bloqueadas'] / 100)}</b> "
            "das faturas bloqueadas. Mostra se o problema é constante ou pontual."
        )
    elif invoiced.empty:
        why = "Sem faturas neste recorte (consignação não tem fatura por item)."
    else:
        why = "Menos de 2 meses com 50 faturas ou mais neste recorte: sem tendência para mostrar."
    section("Bloqueios mês a mês", why)
    if len(monthly) >= 2:
        st.altair_chart(trend(monthly), width="stretch")
    if left_out:
        st.caption(
            f"Pedidos de {month_label(left_out[0])} em diante ficam de fora dos dias e "
            "da tendência: menos da metade já tinha sido paga quando os dados foram extraídos."
        )

# ---- Row 2: where it happens ---------------------------------------------------------
by_area = (
    view.groupby("spend_area")
    .agg(
        itens=("case_id", "count"),
        bloqueio=("bloq", "mean"),
        alterado=("order_changed", "mean"),
        regra=("any_violation", "mean"),
    )
    .query("itens >= 300")
    .sort_values("itens", ascending=False)
)
with st.container(border=True):
    if area != "Todas":
        why = "Uma área selecionada: os números estão nos cartões acima. Escolha <b>Todas</b> para comparar."
    elif len(by_area) > 1 and by_area["bloqueio"].max() > 0:
        worst = by_area["bloqueio"].idxmax()
        why = (
            f"Entre as áreas com 300 itens ou mais, <b>{esc(worst)}</b> tem a maior taxa de "
            f"fatura bloqueada (<b>{pct(by_area.loc[worst, 'bloqueio'])}</b>). Comece pelas "
            "áreas grandes com taxa alta: é onde uma melhoria rende mais."
        )
    elif len(by_area) > 1:
        why = "Nenhuma fatura bloqueada nas áreas deste recorte."
    else:
        why = "Taxas de problema por área de compra (áreas com 300 itens ou mais)."
    section("Onde acontece", why)
    if area != "Todas":
        pass
    elif by_area.empty:
        st.caption("Nenhuma área com 300 itens ou mais neste recorte.")
    else:
        hidden = view["spend_area"].nunique() - len(by_area)
        area_table = by_area.rename_axis("Área").reset_index()
        area_table[["bloqueio", "alterado", "regra"]] *= 100
        area_table["itens"] = area_table["itens"].map(num)
        st.dataframe(
            area_table,
            hide_index=True,
            width="stretch",
            height=table_height(len(area_table)),
            column_config={
                "itens": st.column_config.TextColumn("Itens"),
                "bloqueio": bar_column("Fatura bloqueada"),
                "alterado": bar_column("Pedido alterado"),
                "regra": bar_column("Quebra uma regra"),
            },
        )
        if hidden:
            st.caption(f"{hidden} áreas menores (menos de 300 itens) não aparecem na tabela.")

# ---- Row 3: who breaks the rules -----------------------------------------------------
vendors = (
    view.groupby("vendor")
    .agg(itens=("case_id", "count"), problemas=("any_violation", "sum"))
    .query("problemas > 0")
    .sort_values("problemas", ascending=False)
)
with st.container(border=True):
    if vendors.empty:
        section("Quem quebra as regras", "Nenhum item quebra as regras com esses filtros.")
    else:
        total = vendors["problemas"].sum()
        if len(vendors) <= 10:
            tail = (
                f"Só <b>{len(vendors)} fornecedor{'es' if len(vendors) > 1 else ''}</b> "
                "concentram esses itens."
            )
        else:
            top10 = vendors["problemas"].head(10).sum() / total
            tail = (
                f"Os 10 primeiros fornecedores respondem por <b>{pct(top10)}</b> deles: "
                "poucas conversas resolvem boa parte."
            )
        section(
            "Quem quebra as regras",
            f"<b>{num(total)} {'item' if total == 1 else 'itens'}</b> com problema. {tail}",
        )
        c1, c2 = st.columns([1.1, 1])
        rules = pd.DataFrame(
            {
                "regra": [pt.RULES[r.code][0] for r in RULES],
                "itens": [int(view[r.code].sum()) for r in RULES],
            }
        ).query("itens > 0")
        with c1:
            st.markdown("**Por regra**")
            st.altair_chart(hbar(rules, "regra", "itens", "itens"), width="stretch")
        with c2:
            st.markdown(
                "**Por fornecedor (10 primeiros)**" if len(vendors) > 10 else "**Por fornecedor**"
            )
            vendors["parte"] = 100 * vendors["problemas"] / vendors["itens"]
            top = vendors.head(10).rename_axis("Fornecedor").reset_index()
            top[["itens", "problemas"]] = top[["itens", "problemas"]].map(num)
            st.dataframe(
                top,
                hide_index=True,
                width="stretch",
                height=table_height(min(10, len(vendors))),
                column_config={
                    "itens": st.column_config.TextColumn("Itens"),
                    "problemas": st.column_config.TextColumn("Com problema"),
                    "parte": bar_column("% dos itens dele"),
                },
            )

        with st.expander("Lista de itens para revisar"):
            codes = [r.code for r in RULES if view[r.code].any()]
            chosen = st.selectbox("Regra", codes, format_func=lambda c: pt.RULES[c][0])
            st.caption(pt.RULES[chosen][1])
            review = view.loc[
                view[chosen], ["case_id", "vendor", "spend_area", "tipo", "po_value_eur", "po"]
            ].sort_values("po_value_eur", ascending=False)
            review.columns = ["Item", "Fornecedor", "Área", "Tipo", "Valor (€)", "Data do pedido"]
            shown = review.assign(
                **{
                    "Valor (€)": review["Valor (€)"].map(
                        lambda v: f"{v:,.2f}".translate(str.maketrans(",.", ".,"))
                    ),
                    "Data do pedido": review["Data do pedido"].dt.strftime("%d/%m/%Y"),
                }
            )
            st.dataframe(shown, hide_index=True, width="stretch", height=300)
            # Cells starting with = + - @ (or whitespace) can run as formulas in Excel: prefix them
            safe = review.astype({"Item": str, "Fornecedor": str, "Área": str, "Tipo": str})
            for col in ["Item", "Fornecedor", "Área", "Tipo"]:
                safe[col] = safe[col].where(~safe[col].str.match(r"^[\s=+\-@]"), "'" + safe[col])
            st.download_button(
                "Baixar CSV",
                safe.to_csv(index=False, sep=";", decimal=",").encode("utf-8-sig"),
                file_name=f"itens_{chosen}.csv",
                mime="text/csv",
            )

# ---- Row 4: process map --------------------------------------------------------------
with st.container(border=True):
    section(
        "Como o processo anda",
        "Cada caixa é uma etapa e cada seta, o que veio logo depois. Caminho ideal: "
        "<b>criar pedido → entrada de mercadoria → lançar fatura → pagar</b>.",
    )
    m1, m2 = st.columns([1, 3], vertical_alignment="center")
    kind = m1.segmented_control("Nas setas", ["Quantidade", "Tempo"], default="Quantidade")
    show = m2.toggle("Mostrar mapa", value=False, help="Leva alguns segundos para desenhar.")
    if show:
        sample = view["case_id"]
        if len(sample) > 60_000:
            sample = sample.sample(60_000, random_state=0)
            st.caption("Desenhado a partir de uma amostra de 60 mil itens.")
        st.image(process_map(tuple(sorted(sample)), kind or "Quantidade"), width=860)

st.markdown(
    f"<p class='foot'>Análise e painel: {AUTHOR} · Dados: BPI Challenge 2019 "
    "(4TU.ResearchData) · Valores são de pedidos, não de perdas.</p>",
    unsafe_allow_html=True,
)
