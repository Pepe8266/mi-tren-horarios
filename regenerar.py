#!/usr/bin/env python3
"""Regenera los horarios JSON de Mi Tren desde los GTFS publicos de Renfe.

Escribe en el directorio actual: cer_<nucleo>.json, indice_trenes.json,
ld_paradas.json y ave_lleida_bcn.json.
"""
import csv, json, os, sys, collections, datetime, urllib.request, zipfile, io

CER = "https://ssl.renfe.com/ftransit/Fichero_CER_FOMENTO/fomento_transit.zip"
AVLD = "https://ssl.renfe.com/gtransit/Fichero_AV_LD/google_transit.zip"
DIAS = 14

def hm(s):
    p = str(s).strip().split(":")
    if len(p) < 2:
        return "00:00"
    return p[0].zfill(2) + ":" + p[1].zfill(2)

def descargar(url):
    with urllib.request.urlopen(url, timeout=180) as r:
        return zipfile.ZipFile(io.BytesIO(r.read()))

def dr(z, nombre):
    f = io.TextIOWrapper(z.open(nombre), encoding="utf-8-sig")
    rd = csv.DictReader(f)
    rd.fieldnames = [x.strip() for x in rd.fieldnames]
    return rd

def main():
    print("descargando Cercanias...")
    z = descargar(CER)
    routes = {r["route_id"].strip(): (r.get("route_short_name") or "").strip() for r in dr(z, "routes.txt")}
    stops = {s["stop_id"].strip(): s["stop_name"].strip() for s in dr(z, "stops.txt")}
    cal = list(dr(z, "calendar.txt"))
    svc = {c["service_id"]: c["start_date"] for c in cal}
    hoy = datetime.date.today()
    ventana = {(hoy + datetime.timedelta(days=i)).strftime("%Y%m%d") for i in range(DIAS)}
    fechas = sorted(f for f in set(svc.values()) if f in ventana)
    print("fechas en ventana:", fechas)

    trips = {}
    for t in dr(z, "trips.txt"):
        rid = t["route_id"].strip()
        if rid in routes:
            trips[t["trip_id"].strip()] = (rid, t["service_id"].strip())

    idx = {}
    for tid, (rid, sv) in trips.items():
        num = tid[5:10]
        if num not in idx:
            idx[num] = [rid[:2], routes[rid]]

    # paradas completas por viaje (trip_id), luego se deduplica por numero de tren
    portrip = collections.defaultdict(list)
    for row in dr(z, "stop_times.txt"):
        tid = row["trip_id"].strip()
        if tid not in trips:
            continue
        if svc.get(trips[tid][1]) not in fechas:
            continue
        sid = row["stop_id"].strip()
        hora = (row["arrival_time"] or row["departure_time"]).strip()[:5]
        portrip[tid].append((int(row["stop_sequence"]), "s" + sid, hora))

    porfecha = collections.defaultdict(lambda: collections.defaultdict(lambda: collections.defaultdict(dict)))
    paradas = collections.defaultdict(dict)
    for tid, ps in portrip.items():
        f = svc.get(trips[tid][1])
        rid = trips[tid][0]
        num, lin, nuc = tid[5:10], routes[rid], rid[:2]
        if num in porfecha[nuc][f].setdefault(lin, {}):
            continue
        ps = sorted(ps)
        porfecha[nuc][f][lin][num] = {"d": "", "p": ps}
        for _, sid, _h in ps:
            paradas[nuc][sid] = stops.get(sid[1:], sid)

    for nuc, fechasn in porfecha.items():
        salida = {}
        for f, lineas in fechasn.items():
            salida["f" + f] = {}
            for lin, trenes in lineas.items():
                salida["f" + f][lin] = {"trenes": {}}
                for num, v in trenes.items():
                    ps = [p for p in sorted(v["p"], key=lambda x: x[0])]
                    primero = stops.get(ps[0][1][1:], ps[0][1])
                    ultimo = stops.get(ps[-1][1][1:], ps[-1][1])
                    salida["f" + f][lin]["trenes"]["n" + num] = {
                        "d": f"{primero} - {ultimo}",
                        "p": [[p[1], p[2]] for p in ps],
                        "q": "|".join(p[1] for p in ps),
                    }
        obj = {"nucleo": nuc, "generado": hoy.isoformat(), "paradas": paradas[nuc], "fechas": salida}
        with open(f"cer_{nuc}.json", "w", encoding="utf-8") as fh:
            json.dump(obj, fh, ensure_ascii=False, separators=(",", ":"))
        print("cer_" + nuc + ".json", len(salida), "fechas")
        try:
            nombres_inv = {v: k for k, v in paradas[nuc].items()}
            for fk, linobj in salida.items():
                orig = {}
                for lin, lobj in linobj.items():
                    for num, tobj in lobj["trenes"].items():
                        parr = tobj["p"]
                        m = len(parr)
                        for i in range(m - 1):
                            o = parr[i][0]
                            if o not in orig:
                                orig[o] = {}
                            for j in range(i + 1, m):
                                d = parr[j][0]
                                if d not in orig[o]:
                                    orig[o][d] = []
                                orig[o][d].append([hm(parr[i][1]), hm(parr[j][1]), num])
                for o in orig:
                    for d in orig[o]:
                        orig[o][d].sort()
                dd = {"nucleo": nuc, "fecha": fk, "nombres": nombres_inv, "origenes": orig}
                with open("s_" + nuc + "_" + fk + ".json", "w", encoding="utf-8") as fh:
                    json.dump(dd, fh, ensure_ascii=False, separators=(",", ":"))
            print("indice salidas " + nuc + ": " + str(len(salida)))
        except Exception as e:
            print("AVISO indice:", e)

    with open("indice_trenes.json", "w", encoding="utf-8") as fh:
        json.dump({"generado": hoy.isoformat(), "trenes": {"n" + k: v for k, v in idx.items()}}, fh, ensure_ascii=False, separators=(",", ":"))

    print("descargando AVE/LD...")
    try:
        z2 = descargar(AVLD)
        st2 = {s["stop_id"].strip(): s["stop_name"].strip() for s in dr(z2, "stops.txt")}
        with open("ld_paradas.json", "w", encoding="utf-8") as fh:
            json.dump({"generado": hoy.isoformat(), "paradas": {"s" + k: v for k, v in st2.items()}}, fh, ensure_ascii=False, separators=(",", ":"))
        per = collections.defaultdict(list)
        for row in dr(z2, "stop_times.txt"):
            per[row["trip_id"].strip()].append((int(row["stop_sequence"]), row["stop_id"].strip(),
                                                (row["arrival_time"] or row["departure_time"]).strip()[:5]))
        ave = {}
        for tid, ps in per.items():
            ids = {p[1] for p in ps}
            if not {"78400", "71801"} <= ids:
                continue
            num = tid[:5]
            if num in ave:
                continue
            ps = sorted(ps)
            ave[num] = {"d": f"{st2.get(ps[0][1], ps[0][1])} - {st2.get(ps[-1][1], ps[-1][1])}",
                        "p": [["s" + p[1], p[2]] for p in ps],
                        "q": "|".join("s" + p[1] for p in ps)}
        with open("ave_lleida_bcn.json", "w", encoding="utf-8") as fh:
            json.dump({"generado": hoy.isoformat(), "trenes": {"n" + k: v for k, v in ave.items()}}, fh, ensure_ascii=False, separators=(",", ":"))
        print("AVE:", len(ave), "trenes")
        try:
            nombres_ave = {vv: "s" + kk for kk, vv in st2.items()}
            orig = {}
            for num, v2 in ave.items():
                parr = v2["p"]
                m = len(parr)
                for i in range(m - 1):
                    o = parr[i][0]
                    if o not in orig:
                        orig[o] = {}
                    for j in range(i + 1, m):
                        d = parr[j][0]
                        if d not in orig[o]:
                            orig[o][d] = []
                        orig[o][d].append([hm(parr[i][1]), hm(parr[j][1]), num])
            for o in orig:
                for d in orig[o]:
                    orig[o][d].sort()
            with open("s_ave.json", "w", encoding="utf-8") as fh:
                json.dump({"nombres": nombres_ave, "origenes": orig}, fh, ensure_ascii=False, separators=(",", ":"))
            print("indice AVE ok")
        except Exception as e:
            print("AVISO indice AVE:", e)
    except Exception as e:
        print("AVISO: no se pudo regenerar AVE/LD:", e)

if __name__ == "__main__":
    sys.exit(main())
