import csv
import json
import math
from collections import Counter, defaultdict

ARQUIVO_ENTRADA = "sigma_pulse_500_entrevistas.csv"
ARQUIVO_SAIDA_JSON = "resultado_sigma_pulse.json"

# Limite mínimo de tempo (em segundos) para considerar a entrevista válida
TEMPO_MINIMO_SEGUNDOS = 45

# Metas Populacionais (Exemplo baseado em perfil Censo/TSE típico)
METAS_POPULACAO = {
    "sexo": {
        "Feminino": 0.52,
        "Masculino": 0.48,
    },
    "faixa_etaria": {
        "16-24": 0.16,
        "25-34": 0.21,
        "35-44": 0.21,
        "45-59": 0.24,
        "60+": 0.18,
    },
    "escolaridade": {
        "Fundamental": 0.38,
        "Medio": 0.42,
        "Superior": 0.20,
    },
}


def carregar_dados(caminho):
    with open(caminho, mode="r", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def auditar_fraudes(registros):
    validos = []
    suspeitos = []
    total_por_pesquisador = Counter()
    fraudes_por_pesquisador = Counter()

    for r in registros:
        pid = r["pesquisador_id"]
        total_por_pesquisador[pid] += 1
        duracao = int(float(r["duracao_segundos"]))

        if duracao < TEMPO_MINIMO_SEGUNDOS:
            suspeitos.append(r)
            fraudes_por_pesquisador[pid] += 1
        else:
            validos.append(r)

    ranking_suspeitos = []
    for pid, qtd in fraudes_por_pesquisador.most_common():
        total_p = total_por_pesquisador[pid]
        ranking_suspeitos.append({
            "pesquisador_id": pid,
            "entrevistas_suspeitas": qtd,
            "total_coletado": total_p,
            "taxa_anomalia_pct": round((qtd / total_p) * 100, 1),
        })

    return validos, suspeitos, ranking_suspeitos


def aplicar_raking(registros, metas, iteracoes=15):
    """
    Aplica calibração iterativa proporcional (Raking / IPF)
    para que a amostra reflita exatamente as proporções reais do eleitorado.
    """
    n = len(registros)
    pesos = [1.0] * n

    for _ in range(iteracoes):
        for variavel, alvos in metas.items():
            soma_por_cat = defaultdict(float)
            for i, r in enumerate(registros):
                soma_por_cat[r[variavel]] += pesos[i]

            for i, r in enumerate(registros):
                cat = r[variavel]
                if cat in alvos and soma_por_cat[cat] > 0:
                    meta_absoluta = alvos[cat] * n
                    pesos[i] *= meta_absoluta / soma_por_cat[cat]

    # Limita pesos extremos (trimming) entre 0.3 e 3.0 para estabilidade estatística
    pesos = [max(0.3, min(3.0, p)) for p in pesos]
    # Renormaliza para a soma dos pesos ser igual a N
    soma_final = sum(pesos)
    pesos = [(p / soma_final) * n for p in pesos]
    return pesos


def calcular_margem_erro(pesos):
    """
    Calcula a margem de erro a 95% de confiança (z = 1.96)
    considerando o Efeito do Desenho (DEFF) de Kish devido à ponderação.
    """
    n = len(pesos)
    soma_p = sum(pesos)
    soma_p2 = sum(p ** 2 for p in pesos)
    n_efetivo = (soma_p ** 2) / soma_p2
    deff = n / n_efetivo
    margem = 1.96 * math.sqrt(0.25 / n_efetivo) * 100
    return round(margem, 2), round(deff, 2), round(n_efetivo, 1)


def tabular_comparativo(registros, pesos, campo):
    bruto = Counter()
    ponderado = defaultdict(float)
    n = len(registros)

    for r, w in zip(registros, pesos):
        val = r[campo]
        bruto[val] += 1
        ponderado[val] += w

    tabela = []
    for cat in sorted(bruto.keys(), key=lambda k: ponderado[k], reverse=True):
        pct_bruto = round((bruto[cat] / n) * 100, 1)
        pct_pond = round((ponderado[cat] / n) * 100, 1)
        tabela.append({
            "categoria": cat,
            "bruto_pct": pct_bruto,
            "ponderado_pct": pct_pond,
            "ajuste_pp": round(pct_pond - pct_bruto, 1),
        })
    return tabela


def main():
    print("=" * 62)
    print("  SIGMA PULSE • MOTOR ESTATÍSTICO & AUDITORIA ANTIFRAUDE")
    print("=" * 62)

    registros = carregar_dados(ARQUIVO_ENTRADA)
    total_bruto = len(registros)

    # 1. Auditoria
    validos, suspeitos, ranking_suspeitos = auditar_fraudes(registros)
    print(f"\n[1] AUDITORIA DE CAMPO (limite mínimo: {TEMPO_MINIMO_SEGUNDOS}s)")
    print(f"    • Total recebido:      {total_bruto} entrevistas")
    print(f"    • Válidas (limpas):    {len(validos)}")
    print(f"    • Suspeitas/Descart.:  {len(suspeitos)} ({round(len(suspeitos)/total_bruto*100, 1)}%)")
    if ranking_suspeitos:
        print("    • Pesquisadores em alerta:")
        for item in ranking_suspeitos:
            print(
                f"      - {item['pesquisador_id']}: {item['entrevistas_suspeitas']} suspeitas "
                f"de {item['total_coletado']} ({item['taxa_anomalia_pct']}%)"
            )

    # 2. Ponderação
    pesos = aplicar_raking(validos, METAS_POPULACAO)
    margem_erro, deff, n_efetivo = calcular_margem_erro(pesos)
    print(f"\n[2] RIGOR ESTATÍSTICO (Raking: Sexo + Idade + Escolaridade)")
    print(f"    • Amostra efetiva (N eff): {n_efetivo}")
    print(f"    • Efeito do desenho (DEFF): {deff}")
    print(f"    • Margem de erro (95%):    ±{margem_erro} p.p.")

    # 3. Resultados
    estimulada = tabular_comparativo(validos, pesos, "voto_estimulado")
    rejeicao = tabular_comparativo(validos, pesos, "rejeicao")
    avaliacao = tabular_comparativo(validos, pesos, "avaliacao_prefeito")
    problemas = tabular_comparativo(validos, pesos, "principal_problema")

    print("\n[3] INTENÇÃO DE VOTO ESTIMULADA (Bruta vs. Ponderada)")
    print(f"    {'Opção':<26} {'Bruto':>8} {'Ponderado':>11} {'Ajuste':>9}")
    print("    " + "-" * 56)
    for row in estimulada:
        sinal = "+" if row["ajuste_pp"] > 0 else ""
        print(
            f"    {row['categoria']:<26} {row['bruto_pct']:>7.1f}% "
            f"{row['ponderado_pct']:>10.1f}% {sinal}{row['ajuste_pp']:>7.1f}pp"
        )

    # 4. Exporta JSON para o Portal (Módulo 3)
    resultado_final = {
        "resumo": {
            "total_bruto": total_bruto,
            "total_valido": len(validos),
            "total_suspeito": len(suspeitos),
            "n_efetivo": n_efetivo,
            "deff": deff,
            "margem_erro_pp": margem_erro,
            "nivel_confianca_pct": 95,
        },
        "auditoria": ranking_suspeitos,
        "voto_estimulado": estimulada,
        "rejeicao": rejeicao,
        "avaliacao_prefeito": avaliacao,
        "principal_problema": problemas,
    }

    with open(ARQUIVO_SAIDA_JSON, "w", encoding="utf-8") as f:
        json.dump(resultado_final, f, indent=2, ensure_ascii=False)

    print(f"\n[4] Arquivo '{ARQUIVO_SAIDA_JSON}' gerado com sucesso!")
    print("=" * 62)


if __name__ == "__main__":
    main()
