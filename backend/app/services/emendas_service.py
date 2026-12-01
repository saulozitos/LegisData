"""
Emendas orçamentárias lidas de `fin.emenda`: panorama, busca por localidade e por autor.

Os totais e as quebras (tipo de autor, área, ano, UF) são calculados no banco sobre todas as linhas; só a lista
detalhada é limitada. O tipo de autor e a UF de destino já vêm classificados pela carga do ETL.
"""

import threading
from types import SimpleNamespace
from typing import Any, Dict, List, Optional

from app.core.config import settings
from app.core.errors import ErroDeDominio
from app.core.names import strip_accents
from app.core.numeros import taxa_ou_desconhecida
from sqlalchemy import text
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

# Termo curto casa quase tudo, não usa o índice trigram (que pede 3 caracteres) e obriga a varrer a tabela inteira; só a
# sigla de estado vale com 2. O limite superior fica na rota.
TAMANHO_MINIMO_DA_BUSCA = 3
# Área temática das emendas sem função orçamentária; `financas_service` usa a mesma constante nos agrupamentos do dossiê.
AREA_SEM_FUNCAO = "Outros"
# Uma busca por trecho que não termina neste prazo é cancelada pelo banco e vira pedido de termo mais específico.
TEMPO_MAXIMO_DA_BUSCA_MS = 8000
# Buscas ao mesmo tempo, por processo (configurável, sempre abaixo do pool): além disso a API responde 503 em vez de
# esgotar o pool de conexões.
MAX_BUSCAS_SIMULTANEAS = settings.EMENDAS_MAX_BUSCAS_SIMULTANEAS

DICIONARIO_ORCAMENTO = {
    "termos": {
        "custeio": {
            "termo_tecnico": "GND 3 — Despesas Correntes (Custeio)",
            "traducao": "Dinheiro para o dia a dia",
            "explicacao": "Recursos destinados à manutenção de serviços existentes: compra de remédios, merenda escolar, contas de energia de hospitais e insumos de saúde.",
        },
        "investimento": {
            "termo_tecnico": "GND 4 — Despesas de Capital (Investimentos)",
            "traducao": "Obras e Equipamentos",
            "explicacao": "Recursos aplicados na criação de bens duradouros: construção de postos de saúde, escolas, pavimentação de ruas, compra de ambulâncias e tratores.",
        },
        "empenhado": {
            "termo_tecnico": "Valor Empenhado",
            "traducao": "Dinheiro Reservado",
            "explicacao": "O Governo Federal aprovou o projeto e carimbou o recurso no orçamento. É a promessa formal de pagamento assim que a obra ou serviço for concluído.",
        },
        "pago": {
            "termo_tecnico": "Valor Liquidado / Pago",
            "traducao": "Dinheiro Entregue",
            "explicacao": "O serviço ou etapa da obra foi fiscalizado e o valor já caiu efetivamente na conta bancária da prefeitura ou instituição de destino.",
        },
    },
    "linha_do_tempo": [
        {
            "etapa": 1,
            "nome": "Orçado",
            "status": "Planejado",
            "descricao": "Previsto na Lei Orçamentária Anual do Congresso",
        },
        {
            "etapa": 2,
            "nome": "Reservado (Empenhado)",
            "status": "Garantido",
            "descricao": "Recurso aprovado e carimbado pelo Governo Federal",
        },
        {
            "etapa": 3,
            "nome": "Entregue (Pago)",
            "status": "Disponível na Ponta",
            "descricao": "Valor creditado na conta do município ou instituição beneficiada",
        },
    ],
    "areas_tematicas": {
        "Saúde": {"icone": "🩺", "rotulo": "Saúde e Cuidados Básicos"},
        "Educação": {"icone": "🏫", "rotulo": "Educação e Escolas"},
        "Agricultura": {"icone": "🚜", "rotulo": "Agricultura e Produtores Rurais"},
        "Urbanismo": {"icone": "🏙️", "rotulo": "Cidades, Asfalto e Habitação"},
        "Transporte": {"icone": "🛣️", "rotulo": "Estradas e Transportes"},
        "Segurança pública": {"icone": "🛡️", "rotulo": "Segurança e Proteção Comunitária"},
        "Assistência social": {"icone": "🤝", "rotulo": "Assistência Social e Família"},
        "Saneamento": {"icone": "💧", "rotulo": "Água Limpa e Saneamento Básico"},
        "Cultura": {"icone": "🎭", "rotulo": "Cultura e Patrimônio Histórico"},
        "Desporto e lazer": {"icone": "⚽", "rotulo": "Esporte e Lazer Comunitário"},
        "Defesa nacional": {"icone": "🎖️", "rotulo": "Defesa Nacional e Soberania"},
        "Outros": {"icone": "🏛️", "rotulo": "Desenvolvimento Regional e Outras Áreas"},
    },
}

_ESTADOS_MAP = {
    "ACRE": "AC",
    "ALAGOAS": "AL",
    "AMAPA": "AP",
    "AMAZONAS": "AM",
    "BAHIA": "BA",
    "CEARA": "CE",
    "DISTRITO FEDERAL": "DF",
    "ESPIRITO SANTO": "ES",
    "GOIAS": "GO",
    "MARANHAO": "MA",
    "MATO GROSSO": "MT",
    "MATO GROSSO DO SUL": "MS",
    "MINAS GERAIS": "MG",
    "PARA": "PA",
    "PARAIBA": "PB",
    "PARANA": "PR",
    "PERNAMBUCO": "PE",
    "PIAUI": "PI",
    "RIO DE JANEIRO": "RJ",
    "RIO GRANDE DO NORTE": "RN",
    "RIO GRANDE DO SUL": "RS",
    "RONDONIA": "RO",
    "RORAIMA": "RR",
    "SANTA CATARINA": "SC",
    "SAO PAULO": "SP",
    "SERGIPE": "SE",
    "TOCANTINS": "TO",
}


_UFS = frozenset(_ESTADOS_MAP.values())


def _extrair_uf_bancada(nome_limpo: str) -> str:
    # do nome mais longo para o mais curto: "PARANA" e "PARAIBA" contêm "PARA", "MATO GROSSO DO SUL" contém "MATO GROSSO"
    for estado, uf in sorted(_ESTADOS_MAP.items(), key=lambda par: -len(par[0])):
        if estado in nome_limpo:
            return uf
    return "NACIONAL"


COMISSAO_GENERICA = "Comissão Temática do Congresso"  # comissão que não está na tabela de nomes abaixo


def _traduzir_comissao(nome_limpo: str) -> str:
    traducoes = {
        "SAUDE": "Comissão de Saúde",
        "EDUC": "Comissão de Educação e Cultura",
        "CONST": "Comissão de Constituição e Justiça",
        "ASSUNTOS ECONOMICOS": "Comissão de Assuntos Econômicos",
        "FINANCAS": "Comissão de Finanças e Tributação",
        "AGRICULTURA": "Comissão de Agricultura e Reforma Agrária",
        "MEIO AMBIENTE": "Comissão de Meio Ambiente",
        "SEGURANCA": "Comissão de Segurança Pública",
        "INFRA-ESTRUTURA": "Comissão de Serviços de Infraestrutura",
        "INTEGRACAO": "Comissão de Integração Nacional",
        "DIREITOS HUMANOS": "Comissão de Direitos Humanos",
        "VIACAO": "Comissão de Viação e Transportes",
        "DESENVOLVIMENTO URBANO": "Comissão de Desenvolvimento Urbano",
        "MULHER": "Comissão de Defesa dos Direitos da Mulher",
    }
    for termo, amigavel in traducoes.items():
        if termo in nome_limpo:
            return amigavel
    return COMISSAO_GENERICA


_META_TIPO_AUTOR: Dict[str, Dict[str, str]] = {
    "BANCADA_ESTADUAL": {
        "categoria": "Bancada Estadual",
        "descricao_amigavel": "Recurso definido por votação coletiva de deputados e senadores da bancada deste estado.",
        "icone": "🗺️",
    },
    "RELATOR_GERAL": {
        "categoria": "Relator-Geral do Orçamento",
        "descricao_amigavel": "Recurso alocado pela Comissão Mista de Planos, Orçamentos Públicos e Fiscalização da União.",
        "icone": "⚖️",
    },
    "COMISSAO_INSTITUCIONAL": {
        "categoria": "Comissão Temática",
        "descricao_amigavel": "Verba institucional aprovada por consenso dos membros da {amigavel}.",
        "icone": "🏛️",
    },
    "INDIVIDUAL": {
        "categoria": "Parlamentar Individual",
        "descricao_amigavel": "Recurso da cota orçamentária individual de livre indicação constitucional do parlamentar.",
        "icone": "👤",
    },
}


def meta_do_tipo_de_autor(tipo_autor: str) -> Dict[str, str]:
    """Categoria, ícone e descrição fixos de um tipo de autor (a descrição da comissão leva o nome dela em `{amigavel}`)."""
    return _META_TIPO_AUTOR.get(tipo_autor, _META_TIPO_AUTOR["INDIVIDUAL"])


def perfil_do_autor(autor_nome: str, tipo_autor: str) -> Dict[str, Any]:
    """Descrição humanizada do autor, a partir do tipo que o ETL gravou em `fin.emenda.tipo_autor`."""
    norm = strip_accents(autor_nome or "").upper()
    meta = meta_do_tipo_de_autor(tipo_autor)
    tipo = tipo_autor if tipo_autor in _META_TIPO_AUTOR else "INDIVIDUAL"
    if tipo == "BANCADA_ESTADUAL":
        uf = _extrair_uf_bancada(norm)
        amigavel, uf_referencia = f"Bancada Estadual ({uf})", uf
    elif tipo == "RELATOR_GERAL":
        amigavel, uf_referencia = "Relator-Geral do Orçamento", "BR"
    elif tipo == "COMISSAO_INSTITUCIONAL":
        amigavel, uf_referencia = _traduzir_comissao(norm), "BR"
    else:
        amigavel, uf_referencia = (autor_nome or "").title(), None
    return {
        "tipo_autor": tipo,
        "categoria": meta["categoria"],
        "nome_tecnico": autor_nome,
        "nome_amigavel": amigavel,
        "uf_referencia": uf_referencia,
        "descricao_amigavel": meta["descricao_amigavel"].format(amigavel=amigavel),
        "icone": meta["icone"],
    }


def _area(area: str) -> Dict[str, str]:
    return DICIONARIO_ORCAMENTO["areas_tematicas"].get(area, {"icone": "🏛️", "rotulo": area})


def _por_area(linhas: List[Any]) -> List[Dict[str, Any]]:
    return [
        {
            "area": r.area,
            "rotulo": _area(r.area)["rotulo"],
            "icone": _area(r.area)["icone"],
            "total_empenhado": float(r.empenhado),
            "total_pago": float(r.pago),
            "quantidade": int(r.quantidade),
        }
        for r in linhas
    ]


def _anos(ano_inicio: Optional[int], ano_fim: Optional[int]) -> Dict[str, Optional[int]]:
    if ano_inicio is not None and ano_fim is not None and ano_inicio > ano_fim:
        raise ErroDeDominio(422, "O ano inicial não pode ser maior que o final.")
    return {"ano_inicio": ano_inicio, "ano_fim": ano_fim}


def resumo(db: Session, ano_inicio: Optional[int] = None, ano_fim: Optional[int] = None) -> Dict[str, Any]:
    """Panorama das emendas (de todos os anos ou do período): totais, tipo de autor, área, ano e as dez UFs mais beneficiadas."""
    anos_pedidos = _anos(ano_inicio, ano_fim)
    total = db.execute(
        text(
            "SELECT count(*) AS n, sum(valor_empenhado) AS emp, sum(valor_pago) AS pago FROM fin.emenda WHERE "
            "(CAST(:ano_inicio AS int) IS NULL OR ano >= CAST(:ano_inicio AS int)) AND (CAST(:ano_fim AS int) IS NULL OR ano <= CAST(:ano_fim AS int))"
        ),
        anos_pedidos,
    ).one()
    if not total.n:
        sem_dados = "Nenhuma emenda orçamentária no período informado." if ano_inicio or ano_fim else None
        raise ErroDeDominio(404, sem_dados or "Dados de emendas orçamentárias não encontrados.")
    empenhado, pago = float(total.emp), float(total.pago)

    por_tipo_autor: Dict[str, Any] = {}
    for r in db.execute(
        text(
            "SELECT tipo_autor, sum(valor_empenhado) AS emp, sum(valor_pago) AS pago, count(*) AS n FROM fin.emenda "
            "WHERE (CAST(:ano_inicio AS int) IS NULL OR ano >= CAST(:ano_inicio AS int)) AND (CAST(:ano_fim AS int) IS NULL OR ano <= CAST(:ano_fim AS int)) GROUP BY tipo_autor ORDER BY tipo_autor"
        ),
        anos_pedidos,
    ):
        meta = meta_do_tipo_de_autor(r.tipo_autor)
        por_tipo_autor[r.tipo_autor] = {
            "total_empenhado": float(r.emp),
            "total_pago": float(r.pago),
            "quantidade": int(r.n),
            "categoria": meta["categoria"],
            "icone": meta["icone"],
            "descricao": meta["descricao_amigavel"].format(amigavel=COMISSAO_GENERICA),
        }

    areas = db.execute(
        text(
            "SELECT coalesce(funcao, :sem_funcao) AS area, sum(valor_empenhado) AS empenhado, sum(valor_pago) AS pago, "
            "count(*) AS quantidade FROM fin.emenda WHERE (CAST(:ano_inicio AS int) IS NULL OR ano >= CAST(:ano_inicio AS int)) AND (CAST(:ano_fim AS int) IS NULL OR ano <= CAST(:ano_fim AS int)) GROUP BY 1 ORDER BY pago DESC, 1"
        ),
        {"sem_funcao": AREA_SEM_FUNCAO, **anos_pedidos},
    ).all()
    anos = db.execute(
        text(
            "SELECT ano, sum(valor_empenhado) AS emp, sum(valor_pago) AS pago, count(*) AS n FROM fin.emenda "
            "WHERE (CAST(:ano_inicio AS int) IS NULL OR ano >= CAST(:ano_inicio AS int)) AND (CAST(:ano_fim AS int) IS NULL OR ano <= CAST(:ano_fim AS int)) GROUP BY ano ORDER BY ano"
        ),
        anos_pedidos,
    ).all()
    ufs = db.execute(
        text(
            "SELECT uf, sum(valor_empenhado) AS emp, sum(valor_pago) AS pago, count(*) AS n FROM fin.emenda "
            "WHERE uf IS NOT NULL AND (CAST(:ano_inicio AS int) IS NULL OR ano >= CAST(:ano_inicio AS int)) AND (CAST(:ano_fim AS int) IS NULL OR ano <= CAST(:ano_fim AS int)) GROUP BY uf ORDER BY pago DESC, uf LIMIT 10"
        ),
        anos_pedidos,
    ).all()
    return {
        "estatisticas_gerais": {
            "total_emendas": int(total.n),
            "total_reservado_empenhado_brl": round(empenhado, 2),
            "total_entregue_pago_brl": round(pago, 2),
            "taxa_execucao_pago_pct": taxa_ou_desconhecida(pago, empenhado),
        },
        "por_tipo_autor": por_tipo_autor,
        "por_area_tematica": _por_area(areas),
        "por_ano": {
            str(r.ano): {"total_empenhado": float(r.emp), "total_pago": float(r.pago), "quantidade": int(r.n)}
            for r in anos
        },
        "top_ufs": [
            {"uf": r.uf, "total_empenhado": float(r.emp), "total_pago": float(r.pago), "quantidade": int(r.n)}
            for r in ufs
        ],
        "dicionario": DICIONARIO_ORCAMENTO,
    }


def _termo_valido(db: Session, valor: str, sujeito: str, complemento: str, aceita_sigla: bool = False) -> str:
    """
    Termo da busca sem espaços nas pontas; levanta 400 para caractere nulo ou menos de `TAMANHO_MINIMO_DA_BUSCA`
    caracteres. `sujeito` abre a mensagem do caractere inválido ("A localidade") e `complemento` fecha a do tamanho
    ("da localidade"). Com `aceita_sigla`, a sigla de um estado (2 letras) vale: ela filtra pela coluna `uf`, sem varrer
    o texto.

    O tamanho que conta é o do termo NORMALIZADO pelo banco (`ref.normalizar_texto`: sem acento, minúsculo, espaços
    colapsados), que é o que a busca compara: três acentos combinantes têm 3 caracteres brutos e 0 normalizados, e um
    `LIKE '%%'` casaria a tabela inteira.
    """
    termo = valor.strip()
    if "\x00" in termo:
        raise ErroDeDominio(400, f"{sujeito} contém caractere inválido.")
    if aceita_sigla and _sigla_da_busca(termo):
        return termo
    extra = " ou a sigla do estado" if aceita_sigla else ""
    curto = ErroDeDominio(400, f"Informe ao menos {TAMANHO_MINIMO_DA_BUSCA} caracteres {complemento}{extra}.")
    if len(termo) < TAMANHO_MINIMO_DA_BUSCA:
        raise curto
    if db.execute(_TAMANHO_NORMALIZADO, {"t": termo}).scalar_one() < TAMANHO_MINIMO_DA_BUSCA:
        raise curto
    return termo


_TAMANHO_NORMALIZADO = text("SELECT length(ref.normalizar_texto(:t))")


def _sigla_da_busca(termo: str) -> Optional[str]:
    """Sigla do estado que o termo é (duas letras, sem caixa), ou None. O nome por extenso é busca por trecho."""
    return termo.upper() if len(termo) == 2 and termo.upper() in _UFS else None


def _estagio(valor_pago: Any) -> str:
    return "Dinheiro Entregue" if valor_pago > 0 else "Dinheiro Reservado"


def _item_da_emenda(r: Any) -> Dict[str, Any]:
    """Campos que a emenda da busca por localidade e a da busca por autor têm em comum."""
    return {
        "codigo_emenda": r.codigo_emenda,
        "ano": r.ano,
        "area_tematica": r.area,
        "area_rotulo": _area(r.area)["rotulo"],
        "area_icone": _area(r.area)["icone"],
        "valor_reservado_empenhado": float(r.valor_empenhado),
        "valor_entregue_pago": float(r.valor_pago),
        "estagio": _estagio(r.valor_pago),
    }


# Uma busca é UMA consulta: as emendas que casam entram num CTE materializado e todas as agregações (totais, autores,
# destinos, áreas e a lista) leem dele no mesmo comando. Nada vai para o Python e volta como array, e nenhuma tabela
# temporária é criada por requisição. `:modo` escolhe o filtro e, como o psycopg2 entrega o valor como literal, o
# planejador descarta o ramo que não vale e pode usar os índices trigram. Sigla de estado (SP, MG...) filtra pela coluna
# `uf`, que cobre o estado inteiro ("SÃO PAULO (UF)") e os seus municípios ("CAMPINAS - SP"); "AL" não pode virar um
# trecho que casa SALVADOR e NATAL. Qualquer outro termo, inclusive o nome do estado por extenso, é busca por trecho do
# nome, sem acento nem caixa: "São Paulo" acha a capital e o estado, mas não Campinas, e um município homônimo de estado
# ("Tocantins", em Minas Gerais) continua alcançável.
_BUSCA = text(
    """
    WITH alvo AS MATERIALIZED (
        SELECT id, codigo_emenda, ano, funcao, tipo_emenda, valor_empenhado, valor_pago, autor_texto, tipo_autor,
               localidade_destino
        FROM fin.emenda
        WHERE ((:modo = 'autor' AND (ref.contem_texto(autor_texto, :termo) OR autor_codigo = :termo))
           OR (:modo = 'localidade' AND (
                  (CAST(:sigla AS text) IS NOT NULL AND uf = CAST(:sigla AS text))
               OR (CAST(:sigla AS text) IS NULL AND ref.contem_texto(localidade_destino, :termo)))))
          AND (CAST(:ano_inicio AS int) IS NULL OR ano >= CAST(:ano_inicio AS int)) AND (CAST(:ano_fim AS int) IS NULL OR ano <= CAST(:ano_fim AS int))
    )
    SELECT json_build_object(
        'total', (SELECT json_build_object('n', count(*), 'emp', sum(valor_empenhado), 'pago', sum(valor_pago),
                                           'autores', count(DISTINCT autor_texto)) FROM alvo),
        'autores', (SELECT coalesce(json_agg(a), '[]'::json) FROM (
            SELECT autor_texto, (array_agg(tipo_autor ORDER BY valor_pago DESC, id))[1] AS tipo_autor,
                   count(*) AS quantidade
            FROM alvo GROUP BY autor_texto ORDER BY sum(valor_pago) DESC, autor_texto LIMIT 10) a),
        'destinos', (SELECT coalesce(json_agg(d), '[]'::json) FROM (
            SELECT localidade_destino AS localidade, sum(valor_empenhado) AS total_empenhado,
                   sum(valor_pago) AS total_pago, count(*) AS quantidade
            FROM alvo GROUP BY 1 ORDER BY total_pago DESC, 1 LIMIT 10) d),
        'areas', (SELECT coalesce(json_agg(g), '[]'::json) FROM (
            SELECT coalesce(funcao, :sem_funcao) AS area, sum(valor_empenhado) AS empenhado, sum(valor_pago) AS pago,
                   count(*) AS quantidade
            FROM alvo GROUP BY 1 ORDER BY pago DESC, 1) g),
        'linhas', (SELECT coalesce(json_agg(l), '[]'::json) FROM (
            SELECT codigo_emenda, ano, coalesce(funcao, :sem_funcao) AS area, tipo_emenda, valor_empenhado,
                   valor_pago, autor_texto, tipo_autor, localidade_destino
            FROM alvo ORDER BY ano DESC, valor_pago DESC, id LIMIT :limite) l)
    ) AS resultado
    """
)
_LIMITE_DE_TEMPO = text("SELECT set_config('statement_timeout', :ms, true)")
_BUSCAS_SIMULTANEAS = threading.BoundedSemaphore(MAX_BUSCAS_SIMULTANEAS)


def _objetos(linhas: List[Dict[str, Any]]) -> List[SimpleNamespace]:
    """Linhas do JSON da busca com acesso por atributo, como as linhas do SQLAlchemy que o resto do módulo espera."""
    return [SimpleNamespace(**linha) for linha in linhas]


def _executa_busca(
    db: Session, modo: str, termo: str, limite: int, anos: Optional[Dict[str, Optional[int]]] = None
) -> Dict[str, Any]:
    """
    Roda a busca sob o limite de buscas simultâneas e de tempo. Sem vaga, responde 503; se o banco cancela a consulta por
    demora (SQLSTATE 57014), responde 400 pedindo um termo mais específico. O limite de tempo vale só na transação.
    """
    if not _BUSCAS_SIMULTANEAS.acquire(blocking=False):
        raise ErroDeDominio(503, "Há muitas buscas em andamento; tente de novo em instantes.")
    try:
        db.execute(_LIMITE_DE_TEMPO, {"ms": str(TEMPO_MAXIMO_DA_BUSCA_MS)})
        parametros = {
            "modo": modo,
            "termo": termo,
            "sigla": _sigla_da_busca(termo) if modo == "localidade" else None,
            "sem_funcao": AREA_SEM_FUNCAO,
            "limite": limite,
            **(anos or {"ano_inicio": None, "ano_fim": None}),
        }
        try:
            resultado: Dict[str, Any] = db.execute(_BUSCA, parametros).scalar_one()
        except OperationalError as erro:
            if getattr(erro.orig, "pgcode", None) != "57014":
                raise
            db.rollback()
            raise ErroDeDominio(400, "A busca é ampla demais; informe um termo mais específico.") from erro
        return resultado
    finally:
        _BUSCAS_SIMULTANEAS.release()


def por_localidade(
    db: Session, localidade: str, limite: int, ano_inicio: Optional[int] = None, ano_fim: Optional[int] = None
) -> Dict[str, Any]:
    """Emendas destinadas a uma cidade ou estado (a sigla da UF, ou um trecho do nome sem acento nem caixa)."""
    termo = _termo_valido(db, localidade, "A localidade", "da localidade", aceita_sigla=True)
    dados = _executa_busca(db, "localidade", termo, limite, _anos(ano_inicio, ano_fim))
    total = dados["total"]
    if not total["n"] or not dados["linhas"]:
        raise ErroDeDominio(404, "Nenhuma emenda encontrada para essa localidade.")
    empenhado, pago = float(total["emp"]), float(total["pago"])
    return {
        "localidade_pesquisada": localidade,
        "total_emendas_encontradas": int(total["n"]),
        "total_reservado_empenhado_brl": round(empenhado, 2),
        "total_entregue_pago_brl": round(pago, 2),
        "taxa_execucao_pct": taxa_ou_desconhecida(pago, empenhado),
        "divisao_por_area": _por_area(_objetos(dados["areas"])),
        "emendas": [
            {**_item_da_emenda(r), "autor": perfil_do_autor(r.autor_texto, r.tipo_autor)}
            for r in _objetos(dados["linhas"])
        ],
        "dicionario": DICIONARIO_ORCAMENTO["termos"],
    }


def por_autor(
    db: Session, autor: str, limite: int, ano_inicio: Optional[int] = None, ano_fim: Optional[int] = None
) -> Dict[str, Any]:
    """Emendas de um autor (parlamentar, comissão ou bancada), pelo trecho do nome ou pelo código do autor."""
    termo = _termo_valido(db, autor, "O autor", "do autor")
    dados = _executa_busca(db, "autor", termo, limite, _anos(ano_inicio, ano_fim))
    total = dados["total"]
    if not total["n"] or not dados["linhas"]:
        raise ErroDeDominio(404, "Nenhuma emenda encontrada para esse autor.")
    empenhado, pago = float(total["emp"]), float(total["pago"])
    linhas = _objetos(dados["linhas"])
    return {
        "autor_pesquisado": autor,
        # nome e tipo vêm da mesma emenda (a de maior valor pago no ano mais recente), nunca de linhas diferentes
        "perfil_autor": perfil_do_autor(linhas[0].autor_texto, linhas[0].tipo_autor),
        # a busca por trecho pode reunir autores diferentes ("SILVA"); os totais abaixo somam todos eles
        "quantidade_autores": int(total["autores"]),
        "autores_encontrados": [
            {**perfil_do_autor(r.autor_texto, r.tipo_autor), "quantidade": int(r.quantidade)}
            for r in _objetos(dados["autores"])
        ],
        "total_emendas_enviadas": int(total["n"]),
        "total_reservado_empenhado_brl": round(empenhado, 2),
        "total_entregue_pago_brl": round(pago, 2),
        "taxa_execucao_pct": taxa_ou_desconhecida(pago, empenhado),
        "top_destinos": [
            {
                "localidade": r.localidade,
                "total_empenhado": float(r.total_empenhado),
                "total_pago": float(r.total_pago),
                "quantidade": int(r.quantidade),
            }
            for r in _objetos(dados["destinos"])
        ],
        "por_area_tematica": _por_area(_objetos(dados["areas"])),
        "emendas": [{**_item_da_emenda(r), "localidade_destino": r.localidade_destino} for r in linhas],
    }
