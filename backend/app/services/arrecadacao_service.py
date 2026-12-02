"""Impostômetro: receitas realizadas da União por ano, mês e origem, lidas de `eco.receita_federal_mensal` (carga diária)."""

from datetime import date
from typing import Any, Dict, Optional

from app.core.errors import ErroDeDominio
from sqlalchemy import text
from sqlalchemy.orm import Session

_ANOS_SQL = text("SELECT DISTINCT ano FROM eco.receita_federal_mensal ORDER BY ano DESC")
_POR_MES_E_ORIGEM_SQL = text(
    """
    SELECT r.mes, r.origem, coalesce(o.grupo, 'OUTRAS') AS grupo, sum(r.valor_realizado) AS valor
    FROM eco.receita_federal_mensal r LEFT JOIN ref.origem_receita o ON o.origem = r.origem
    WHERE r.ano = :ano GROUP BY r.mes, r.origem, o.grupo ORDER BY r.mes, r.origem
    """
)
_ATUALIZADO_SQL = text("SELECT max(atualizado_em) FROM eco.receita_federal_mensal WHERE ano = :ano")

GRUPOS = {
    "TRIBUTARIA": "Tributos e contribuições",
    "FINANCEIRA": "Operações financeiras (dívida nova e retorno de empréstimos)",
    "OUTRAS": "Outras receitas",
}


def arrecadacao_do_ano(db: Session, ano: Optional[int], hoje: Optional[date] = None) -> Dict[str, Any]:
    """
    Quanto a União arrecadou no ano (tributos e contribuições), mês a mês e por origem. As operações financeiras (dívida nova)
    e as demais receitas vêm separadas para a tela não somar empréstimo como se fosse imposto. Sem dado do ano, 404.
    """
    anos = [int(ano_da_base) for ano_da_base in db.execute(_ANOS_SQL).scalars().all()]
    if not anos:
        raise ErroDeDominio(404, "A base ainda não tem receitas federais.")
    escolhido = ano if ano is not None else anos[0]
    if escolhido not in anos:
        raise ErroDeDominio(404, f"A base não tem receitas federais de {escolhido}.")
    linhas = db.execute(_POR_MES_E_ORIGEM_SQL, {"ano": escolhido}).mappings().all()
    por_mes: Dict[int, Dict[str, float]] = {}
    por_origem: Dict[str, Dict[str, Any]] = {}
    por_grupo: Dict[str, float] = {g: 0.0 for g in GRUPOS}
    for r in linhas:
        valor = float(r["valor"])
        mes = por_mes.setdefault(int(r["mes"]), {g: 0.0 for g in GRUPOS})
        mes[r["grupo"]] += valor
        por_grupo[r["grupo"]] += valor
        origem = por_origem.setdefault(r["origem"], {"origem": r["origem"], "grupo": r["grupo"], "valor": 0.0})
        origem["valor"] += valor
    meses = sorted(por_mes)
    total = por_grupo["TRIBUTARIA"]
    hoje = hoje or date.today()
    # a média por segundo só tem sentido no ano corrente (os dias decorridos); em ano fechado vale o ano todo
    dias = (hoje - date(escolhido, 1, 1)).days + 1 if escolhido == hoje.year else (366 if escolhido % 4 == 0 else 365)
    atualizado = db.execute(_ATUALIZADO_SQL, {"ano": escolhido}).scalar()
    return {
        "ano": escolhido,
        "anos_disponiveis": anos,
        "atualizado_em": atualizado.isoformat() if atualizado else None,
        "arrecadacao_total": round(total, 2),
        "por_segundo": round(total / (dias * 86400), 2) if dias > 0 else None,
        "ultimo_mes_com_dado": meses[-1] if meses else None,
        "por_grupo": [{"grupo": g, "rotulo": GRUPOS[g], "valor": round(v, 2)} for g, v in por_grupo.items()],
        "por_mes": [
            {"mes": m, "arrecadacao": round(por_mes[m]["TRIBUTARIA"], 2), "financeiras": round(por_mes[m]["FINANCEIRA"], 2),
             "outras": round(por_mes[m]["OUTRAS"], 2)}
            for m in meses
        ],  # fmt: skip
        "por_origem": sorted(
            ({**o, "valor": round(o["valor"], 2)} for o in por_origem.values()), key=lambda o: -o["valor"]
        ),
        "metodologia": (
            "Receita realizada da União lançada no SIAFI e publicada pelo Portal da Transparência. Arrecadação = tributos e "
            "contribuições; operações de crédito (dívida nova) e amortizações de empréstimos não são arrecadação e ficam à "
            "parte. O dado de um mês pode ser ajustado nas cargas seguintes."
        ),
    }
