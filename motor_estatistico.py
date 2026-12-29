import csv
import json
import math
import os
import urllib.request
from collections import Counter, defaultdict

ARQUIVO_ENTRADA = "sigma_pulse_500_entrevistas.csv"
ARQUIVO_SAIDA_JSON = "resultado_sigma_pulse.json"
TEMPO_MINIMO_SEGUNDOS = 45

METAS_POPULACAO = {
    "sexo": {"Feminino": 0.52, "Masculino": 0.48},
    "faixa_etaria": {"16-24": 0.16, "25-34": 0.21, "35-44": 0.21, "45-59": 0.24, "60+": 0.18},
    "escolaridade": {"Fundamental": 0.38, "Medio": 0.42, "Superior": 0.20},
}


def carregar_dados(caminho):
    with open(caminho, mode="r", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def auditar_fraudes(registros):
    validos, suspeitos, pontos_gps = [], [], []
    total_por_p = Counter()
    fraudes_por_p = Counter()

    for r in registros:
        pid = r["pesquisador_id"]
        total_por_p[pid] += 1
        duracao = int(float(str(r["duracao_segundos"]).replace(",", ".").strip()))
        is_suspeita = duracao < TEMPO_MINIMO_SEGUNDOS

        if is_suspeita:
            suspeitos.append(r)
            fraudes_por_p[pid] += 1
        else:
            validos.append(r)

       if r.get("gps_lat") and r.get("gps_lng"):
            pontos_gps.append({
                "lat": float(str(r["gps_lat"]).replace(",", ".").strip()),
                "lng": float(str(r["gps_lng"]).replace(",", ".").strip()),
                "pesquisador": pid,
                "duracao": duracao,
                "regiao": r.get("regiao", ""),
                "suspeita": is_suspeita,
            })

    ranking = [
        {
            "pesquisador_id": pid,
            "entrevistas_suspeitas": qtd,
            "total_coletado": total_por_p[pid],
            "taxa_anomalia_pct": round((qtd / total_por_p[pid]) * 100, 1),
        }
        for pid, qtd in fraudes_por_p.most_common()
    ]
    return validos, suspeitos, ranking, pontos_gps


def aplicar_raking(registros, metas, iteracoes=15):
    n = len(registros)
    pesos = [1.0] * n
    for _ in range(iteracoes):
        for var, alvos in metas.items():
            soma = defaultdict(float)
            for i, r in enumerate(registros):
                soma[r[var]] += pesos[i]
            for i, r in enumerate(registros):
                cat = r[var]
                if cat in alvos and soma[cat] > 0:
                    pesos[i] *= (alvos[cat] * n) / soma[cat]
    pesos = [max(0.3, min(3.0, p)) for p in pesos]
    s = sum(pesos)
    return [(p / s) * n for p in pesos]


def calcular_margem_erro(pesos):
    n = len(pesos)
    sp = sum(pesos)
    sp2 = sum(p ** 2 for p in pesos)
    n_eff = (sp ** 2) / sp2
    deff = n / n_eff
    margem = 1.96 * math.sqrt(0.25 / n_eff) * 100
    return round(margem, 2), round(deff, 2), round(n_eff, 1)


def tabular_comparativo(registros, pesos, campo):
    bruto = Counter()
    pond = defaultdict(float)
    n = len(registros)
    for r, w in zip(registros, pesos):
        val = r[campo]
        bruto[val] += 1
        pond[val] += w
    return [
        {
            "categoria": cat,
            "bruto_pct": round((bruto[cat] / n) * 100, 1),
            "ponderado_pct": round((pond[cat] / n) * 100, 1),
            "ajuste_pp": round(round((pond[cat] / n) * 100, 1) - round((bruto[cat] / n) * 100, 1), 1),
        }
        for cat in sorted(bruto.keys(), key=lambda k: pond[k], reverse=True)
    ]


def gerar_parecer_ia(resumo, estimulada, rejeicao, avaliacao, auditoria):
    api_key = os.environ.get("GEMINI_API_KEY")
    candidatos = [x for x in estimulada if x["categoria"] not in ("Branco/Nulo", "Indeciso")]
    lider = candidatos[0] if candidatos else estimulada[0]
    segundo = candidatos[1] if len(candidatos) > 1 else lider

    # Fallback local elegante (caso não haja chave GEMINI_API_KEY configurada)
    fallback = (
        f"Com {resumo['total_valido']} entrevistas válidas (após descarte automático de "
        f"{resumo['total_suspeito']} registros abaixo de {TEMPO_MINIMO_SEGUNDOS}s) e margem de erro "
        f"de ±{resumo['margem_erro_pp']} p.p. (DEFF {resumo['deff']}), {lider['categoria']} lidera "
        f"o cenário ponderado com {lider['ponderado_pct']}%, contra {segundo['ponderado_pct']}% de "
        f"{segundo['categoria']}. O ajuste de Raking alterou o resultado bruto de {lider['categoria']} "
        f"em {'+' if lider['ajuste_pp'] > 0 else ''}{lider['ajuste_pp']} p.p."
    )

    if not api_key:
        return fallback

    prompt = (
        "Você é um cientista de dados eleitorais sênior. Escreva um parecer executivo objetivo "
        "em 2 parágrafos curtos (português do Brasil) sobre esta pesquisa municipal. "
        "Destaque a liderança ponderada vs. bruta, a margem de erro e os alertas de auditoria de campo.\n"
        f"Resumo: {json.dumps(resumo, ensure_ascii=False)}\n"
        f"Voto Estimulado: {json.dumps(estimulada, ensure_ascii=False)}\n"
        f"Rejeição: {json.dumps(rejeicao, ensure_ascii=False)}\n"
        f"Avaliação Gestão: {json.dumps(avaliacao, ensure_ascii=False)}\n"
        f"Auditoria: {json.dumps(auditoria, ensure_ascii=False)}"
    )

    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent?key={api_key}"
    payload = json.dumps({"contents": [{"parts": [{"text": prompt}]}]}).encode("utf-8")
    req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"})

    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            return data["candidates"][0]["content"]["parts"][0]["text"].strip()
    except Exception as e:
        print(f"[Aviso IA] Usando fallback local ({e})")
        return fallback


def main():
    registros = carregar_dados(ARQUIVO_ENTRADA)
    validos, suspeitos, ranking, pontos_gps = auditar_fraudes(registros)
    pesos = aplicar_raking(validos, METAS_POPULACAO)
    margem, deff, n_eff = calcular_margem_erro(pesos)

    estimulada = tabular_comparativo(validos, pesos, "voto_estimulado")
    rejeicao = tabular_comparativo(validos, pesos, "rejeicao")
    avaliacao = tabular_comparativo(validos, pesos, "avaliacao_prefeito")
    problemas = tabular_comparativo(validos, pesos, "principal_problema")

    resumo = {
        "total_bruto": len(registros),
        "total_valido": len(validos),
        "total_suspeito": len(suspeitos),
        "n_efetivo": n_eff,
        "deff": deff,
        "margem_erro_pp": margem,
        "nivel_confianca_pct": 95,
    }

    parecer = gerar_parecer_ia(resumo, estimulada, rejeicao, avaliacao, ranking)

    resultado_final = {
        "resumo": resumo,
        "parecer_ia": parecer,
        "auditoria": ranking,
        "mapa_gps": pontos_gps,
        "voto_estimulado": estimulada,
        "rejeicao": rejeicao,
        "avaliacao_prefeito": avaliacao,
        "principal_problema": problemas,
    }

    with open(ARQUIVO_SAIDA_JSON, "w", encoding="utf-8") as f:
        json.dump(resultado_final, f, indent=2, ensure_ascii=False)
    print(f"Sucesso! {ARQUIVO_SAIDA_JSON} atualizado com {len(pontos_gps)} pontos GPS e parecer executivo.")


if __name__ == "__main__":
    main()
