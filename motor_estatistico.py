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
