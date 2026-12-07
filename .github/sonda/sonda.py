import io, zipfile, requests
B = "https://anncsu.open.agenziaentrate.gov.it/age-inspire/opendata/anncsu/getds.php?"
for cod in ("STRAD_VALL", "INDIR_VALL", "INDIR_ITA"):
    r = requests.get(B + cod, timeout=300, stream=cod != "INDIR_ITA", headers={"User-Agent": "Mozilla/5.0"})
    print(cod, r.status_code, r.headers.get("content-type"), r.headers.get("content-length"), r.headers.get("content-disposition"))
    if cod == "INDIR_ITA":
        r.close(); continue
    b = r.content
    print(" bytes", len(b), b[:4])
    if b[:2] == b"PK":
        z = zipfile.ZipFile(io.BytesIO(b))
        for n in z.namelist():
            print("  ", n, z.getinfo(n).file_size)
            with z.open(n) as f:
                testa = f.read(1500)
            print(testa.decode("latin-1"))
    else:
        print(b[:1500].decode("latin-1"))
