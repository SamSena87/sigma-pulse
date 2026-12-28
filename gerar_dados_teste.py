import csv
import random
import uuid
from datetime import datetime, timedelta

# Semente fixa para manter os mesmos dados toda vez que rodar (opcional)
random.seed(42)

ARQUIVO_SAIDA = "sigma_pulse_500_entrevistas.csv"
TOTAL_ENTREVISTAS = 500

# Opções idênticas às do app.js / index.html da Sigma Pulse Municipal
PESQUISADORES = [f"P-{str(i).zfill(3)}" for i in range(1, 11)]  # P-001 até P-010

REGIOES = ["Centro", "Zona Norte", "Zona Sul", "Zona Leste", "Zona Rural"]
PESOS_REGIAO = [0.22, 0.25, 0.20, 0.18, 0.15]

# Amostra propositalmente enviesada (para testar o motor de ponderação depois)
SEXOS = ["Feminino", "Masculino"]
PESOS_SEXO = [0.46, 0.54]  # Na população real costuma ser ~52% Fem / 48% Masc

FAIXAS_ETARIAS = ["16-24", "25-34", "35-44", "45-59", "60+"]
PESOS_IDADE = [0.24, 0.26, 0.22, 0.18, 0.10]  # Mais jovens na amostra do que no Censo

ESCOLARIDADES = ["Fundamental", "Medio", "Superior"]
PESOS_ESCOLARIDADE = [0.22, 0.43, 0.35]  # Mais ensino superior na amostra

RENDAS = ["Ate 2 SM", "2 a 5 SM", "Mais de 5 SM", "NS/NR"]
PESOS_RENDA = [0.40, 0.38, 0.17, 0.05]

CANDIDATOS_ESTIMULADA = [
    "Ana Silva (Partido A)",
    "Bruno Costa (Partido B)",
    "Carla Mendes (Partido C)",
    "Branco/Nulo",
    "Indeciso",
]

CANDIDATOS_REJEICAO = [
    "Ana Silva (Partido A)",
    "Bruno Costa (Partido B)",
    "Carla Mendes (Partido C)",
    "Rejeita todos",
    "Nao rejeita nenhum",
]

FIRMEZA_OPCOES = ["Definitivo", "Pode mudar", "NS/NR"]
AVALIACAO_OPCOES = ["Otima/Boa", "Regular", "Ruim/Pessima", "NS/NR"]
PROBLEMAS_OPCOES = ["Saude", "Infraestrutura", "Seguranca", "Educacao", "Emprego"]

# Coordenadas fictícias simulando pontos de uma cidade
LAT_BASE = -4.8580
LNG_BASE = -43.3560

# Ordem exata das colunas geradas pelo app.js
COLUNAS = [
    "id",
    "timestamp",
    "pesquisador_id",
    "duracao_segundos",
    "gps_lat",
    "gps_lng",
    "gps_precisao_m",
    "sincronizado",
    "regiao",
    "sexo",
    "faixa_etaria",
    "escolaridade",
    "renda",
    "voto_espontaneo",
    "voto_estimulado",
    "rejeicao",
    "firmeza_voto",
    "avaliacao_prefeito",
    "principal_problema",
]


def gerar_voto_estimulado(escolaridade, faixa_etaria):
    """Cria uma leve tendência real por perfil para a ponderação fazer diferença."""
    pesos = [0.34, 0.29, 0.18, 0.09, 0.10]  # Ana, Bruno, Carla, B/N, Indeciso
    if escolaridade == "Superior":
        pesos = [0.28, 0.36, 0.20, 0.08, 0.08]
    elif escolaridade == "Fundamental":
        pesos = [0.42, 0.22, 0.15, 0.10, 0.11]

    if faixa_etaria in ["16-24", "25-34"]:
        pesos = [pesos[0] - 0.04, pesos[1] + 0.02, pesos[2] + 0.04, pesos[3], pesos[4] - 0.02]

    return random.choices(CANDIDATOS_ESTIMULADA, weights=pesos, k=1)[0]


def gerar_voto_espontaneo(estimulado):
    """Em pesquisas reais, muitos respondem NS/NR na espontânea."""
    if estimulado in ["Branco/Nulo", "Indeciso"] or random.random() < 0.42:
        return "NS/NR"
    return estimulado.split(" (")[0]  # Ex: "Ana Silva"


def gerar_rejeicao(estimulado):
    """Evita que o eleitor rejeite o mesmo candidato em que acabou de votar."""
    opcoes = [c for c in CANDIDATOS_REJEICAO if c != estimulado]
    pesos = [1.0] * len(opcoes)
    if "Bruno Costa (Partido B)" in opcoes:
        pesos[opcoes.index("Bruno Costa (Partido B)")] = 1.4
    if "Ana Silva (Partido A)" in opcoes:
        pesos[opcoes.index("Ana Silva (Partido A)")] = 1.2
    return random.choices(opcoes, weights=pesos, k=1)[0]


def main():
    agora = datetime.now()
    linhas = []

    for _ in range(TOTAL_ENTREVISTAS):
        regiao = random.choices(REGIOES, weights=PESOS_REGIAO, k=1)[0]
        sexo = random.choices(SEXOS, weights=PESOS_SEXO, k=1)[0]
        faixa_etaria = random.choices(FAIXAS_ETARIAS, weights=PESOS_IDADE, k=1)[0]
        escolaridade = random.choices(ESCOLARIDADES, weights=PESOS_ESCOLARIDADE, k=1)[0]
        renda = random.choices(RENDAS, weights=PESOS_RENDA, k=1)[0]

        voto_estimulado = gerar_voto_estimulado(escolaridade, faixa_etaria)
        voto_espontaneo = gerar_voto_espontaneo(voto_estimulado)
        rejeicao = gerar_rejeicao(voto_estimulado)

        # Se vota na Ana (situação), tende a avaliar melhor a gestão
        if voto_estimulado == "Ana Silva (Partido A)":
            avaliacao = random.choices(AVALIACAO_OPCOES, weights=[0.55, 0.30, 0.10, 0.05], k=1)[0]
        elif voto_estimulado == "Bruno Costa (Partido B)":
            avaliacao = random.choices(AVALIACAO_OPCOES, weights=[0.12, 0.28, 0.55, 0.05], k=1)[0]
        else:
            avaliacao = random.choices(AVALIACAO_OPCOES, weights=[0.25, 0.35, 0.30, 0.10], k=1)[0]

        firmeza = random.choices(FIRMEZA_OPCOES, weights=[0.58, 0.34, 0.08], k=1)[0]
        problema = random.choices(PROBLEMAS_OPCOES, weights=[0.34, 0.24, 0.18, 0.12, 0.12], k=1)[0]

        # Simula ~4% de entrevistas suspeitas (preenchidas rápido demais) para testar auditoria
        if random.random() < 0.04:
            duracao = random.randint(12, 28)
            pesquisador = random.choice(["P-004", "P-009"])
        else:
            duracao = random.randint(95, 320)
            pesquisador = random.choice(PESQUISADORES)

        # Timestamp distribuído nos últimos 3 dias
        segundos_atras = random.randint(0, 3 * 24 * 3600)
        ts = (agora - timedelta(seconds=segundos_atras)).isoformat() + "Z"

        # GPS com leve variação por região
        offset_lat = random.uniform(-0.035, 0.035)
        offset_lng = random.uniform(-0.035, 0.035)

        linhas.append({
            "id": str(uuid.uuid4()),
            "timestamp": ts,
            "pesquisador_id": pesquisador,
            "duracao_segundos": duracao,
            "gps_lat": round(LAT_BASE + offset_lat, 6),
            "gps_lng": round(LNG_BASE + offset_lng, 6),
            "gps_precisao_m": random.randint(5, 45),
            "sincronizado": False,
            "regiao": regiao,
            "sexo": sexo,
            "faixa_etaria": faixa_etaria,
            "escolaridade": escolaridade,
            "renda": renda,
            "voto_espontaneo": voto_espontaneo,
            "voto_estimulado": voto_estimulado,
            "rejeicao": rejeicao,
            "firmeza_voto": firmeza,
            "avaliacao_prefeito": avaliacao,
            "principal_problema": problema,
        })

    with open(ARQUIVO_SAIDA, mode="w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=COLUNAS, quoting=csv.QUOTE_ALL)
        writer.writeheader()
        writer.writerows(linhas)

    print(f"Sucesso! Arquivo '{ARQUIVO_SAIDA}' gerado com {TOTAL_ENTREVISTAS} entrevistas.")


if __name__ == "__main__":
    main()
