"""Painel do processo de compras (P2P).

Rodar:
    uv run streamlit run app/dashboard.py
"""

import tempfile
from pathlib import Path

import pandas as pd
import streamlit as st

from p2p import pt, viz
from p2p.cases import case_table
from p2p.conformance import RULES
from p2p.load import EVENTS_PARQUET, connect

st.set_page_config(page_title="Processo de compras", layout="wide")


@st.cache_data(show_spinner="Carregando os dados...")
def load_cases() -> pd.DataFrame:
    cases = case_table(connect())
    cases["tipo"] = cases["item_category"].map(pt.CATEGORIES)
    cases["caminho"] = cases["variant"].fillna("").map(pt.variant)
    return cases


@st.cache_data(show_spinner="Desenhando o mapa...")
def process_map(case_ids: tuple[str, ...], kind: str) -> bytes:
    """Mapa do processo (PNG) com quantidade ou tempo em cada seta."""
    con = connect()
    con.register("selected", pd.DataFrame({"case_id": case_ids}))
    events = con.sql(f"""
        SELECT e.case_id, e.activity, e.ts
        FROM events e JOIN selected USING (case_id)
        WHERE e.activity NOT IN {viz.VENDOR_ACTIVITIES}
    """).df()
    events["activity"] = events["activity"].map(pt.activity)
    log = viz.to_pm4py(events)
    draw = viz.save_frequency_map if kind == "quantidade" else viz.save_performance_map
    with tempfile.TemporaryDirectory() as tmp:
        return draw(log, Path(tmp) / "mapa.png").read_bytes()


def percent(value: float) -> str:
    return f"{100 * value:.1f}%".replace(".", ",")


def number(value: float) -> str:
    return f"{value:,.0f}".replace(",", ".")


if not EVENTS_PARQUET.exists():
    st.error("Sem dados. Rode `uv run python scripts/download.py` e `uv run python -m p2p.load`.")
    st.stop()

cases = load_cases()

# ---- Filtros -------------------------------------------------------------------------
st.sidebar.header("Filtros")
tipos = st.sidebar.multiselect(
    "Tipo de compra",
    list(pt.CATEGORIES.values()),
    default=[pt.CATEGORIES["3-way match, invoice before GR"]],
    placeholder="Todos os tipos",
    help="3 vias: o pagamento exige pedido, entrada de mercadoria e fatura batendo.",
)
areas = st.sidebar.multiselect(
    "Área de compra", sorted(cases["spend_area"].unique()), placeholder="Todas as áreas"
)

view = cases
if tipos:
    view = view[view["tipo"].isin(tipos)]
if areas:
    view = view[view["spend_area"].isin(areas)]

st.sidebar.caption(f"{number(len(view))} de {number(len(cases))} itens de pedido")
st.sidebar.caption(
    "Dados reais e anônimos de uma multinacional, 2018: "
    "[BPI Challenge 2019](https://doi.org/10.4121/uuid:d06aff4b-79f0-45e6-8ec8-e19730c248f1)"
)

st.title("Compras: como o processo funciona de verdade")
st.caption(
    "Do pedido ao pagamento, reconstruído a partir dos registros do sistema (process mining)."
)

if view.empty:
    st.warning("Nenhum item com esses filtros.")
    st.stop()

resumo, mapa, atrasos, regras = st.tabs(["Resumo", "Mapa do processo", "Atrasos", "Regras"])

# ---- Resumo --------------------------------------------------------------------------
with resumo:
    paid = view.dropna(subset=["days_po_to_clear"])
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Itens de pedido", number(len(view)))
    c2.metric("Seguem o caminho ideal", percent(view["happy_path"].mean()))
    c3.metric(
        "Do pedido ao pagamento",
        f"{paid['days_po_to_clear'].median():.0f} dias" if len(paid) else "—",
        help="Mediana, só itens já pagos.",
    )
    c4.metric("Quebram alguma regra", percent(view["any_violation"].mean()))

    st.subheader("Caminhos mais comuns")
    st.caption(
        "Caminho ideal: Criar pedido → Entrada de mercadoria → Lançar fatura → Pagar fatura."
    )
    top = view["caminho"].value_counts().head(8)
    st.dataframe(
        pd.DataFrame(
            {
                "Caminho": top.index,
                "Itens": top.values,
                "% dos itens": [percent(v) for v in top.values / len(view)],
            }
        ),
        hide_index=True,
        width="stretch",
    )

# ---- Mapa do processo ----------------------------------------------------------------
with mapa:
    kind = st.radio(
        "Mostrar nas setas",
        ["quantidade", "tempo"],
        format_func={"quantidade": "Quantas vezes", "tempo": "Quanto tempo (mediana)"}.get,
        horizontal=True,
    )
    st.caption(
        "Cada caixa é uma etapa; cada seta, o que veio logo depois. "
        "Setas grossas são os caminhos mais comuns; no tempo, vermelho é lento."
    )
    sample = view["case_id"]
    if len(sample) > 60_000:
        sample = sample.sample(60_000, random_state=0)
    st.image(process_map(tuple(sorted(sample)), kind))

# ---- Atrasos -------------------------------------------------------------------------
with atrasos:
    st.caption("Itens já pagos: quanto tempo do pedido ao pagamento, com e sem problemas.")
    paid = view.dropna(subset=["days_po_to_clear"])
    group = (
        paid["payment_block"].map({True: "bloqueio", False: ""})
        + paid["order_changed"].map({True: "mudança", False: ""})
    ).map(
        {
            "": "Sem problemas",
            "bloqueio": "Fatura bloqueada",
            "mudança": "Pedido alterado",
            "bloqueiomudança": "Bloqueada e alterado",
        }
    )
    days = paid.groupby(group)["days_po_to_clear"].median().round(0)
    order = ["Sem problemas", "Fatura bloqueada", "Pedido alterado", "Bloqueada e alterado"]
    days = days.reindex([o for o in order if o in days.index])
    st.bar_chart(days, horizontal=True, x_label="", y_label="dias (mediana)", sort=False)

    if "Sem problemas" in days.index and len(days) > 1:
        worst = days.drop("Sem problemas").max()
        st.info(
            f"Um item sem problemas leva **{days['Sem problemas']:.0f} dias**. "
            f"Com problemas, chega a **{worst:.0f} dias**."
        )

    st.subheader("Por área de compra")
    by_area = (
        view.groupby("spend_area")
        .agg(
            Itens=("case_id", "count"),
            bloqueio=("payment_block", "mean"),
            alterado=("order_changed", "mean"),
        )
        .query("Itens >= 500")
        .sort_values("bloqueio", ascending=False)
    )
    by_area["% com fatura bloqueada"] = by_area.pop("bloqueio").map(percent)
    by_area["% com pedido alterado"] = by_area.pop("alterado").map(percent)
    st.dataframe(by_area.rename_axis("Área"), width="stretch")

# ---- Regras --------------------------------------------------------------------------
with regras:
    st.caption("Regras do 3 vias (pedido × entrada × fatura). O valor é o dos pedidos, não perda.")
    rows = []
    for rule in RULES:
        title, why = pt.RULES[rule.code]
        hit = view[view[rule.code]]
        rows.append(
            {
                "Regra": title,
                "O que significa": why,
                "Itens": len(hit),
                "% dos itens": percent(len(hit) / len(view)),
                "Valor dos pedidos (€)": number(hit["po_value_eur"].sum()),
            }
        )
    st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")

    st.subheader("Fornecedores com mais problemas")
    vendors = (
        view.groupby("vendor")
        .agg(Itens=("case_id", "count"), Problemas=("any_violation", "sum"))
        .query("Problemas > 0")
        .sort_values("Problemas", ascending=False)
    )
    if vendors.empty:
        st.success("Nenhum problema com esses filtros.")
    else:
        vendors["% de todos os problemas (acumulado)"] = (
            vendors["Problemas"].cumsum() / vendors["Problemas"].sum()
        ).map(percent)
        st.dataframe(vendors.head(10).rename_axis("Fornecedor"), width="stretch")

    st.subheader("Itens para revisar")
    codes = [r.code for r in RULES]
    chosen = st.selectbox("Regra", codes, format_func=lambda c: pt.RULES[c][0])
    review = view.loc[
        view[chosen], ["case_id", "vendor", "spend_area", "tipo", "po_value_eur", "po"]
    ].sort_values("po_value_eur", ascending=False)
    review.columns = ["Item", "Fornecedor", "Área", "Tipo", "Valor (€)", "Data do pedido"]
    st.dataframe(review, hide_index=True, width="stretch")
    st.download_button(
        "Baixar em CSV",
        review.to_csv(index=False, sep=";", decimal=",").encode("utf-8-sig"),
        file_name=f"itens_{chosen}.csv",
        mime="text/csv",
    )
