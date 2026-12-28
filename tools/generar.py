#!/usr/bin/env python3
"""Genera les pàgines estàtiques de Portantveus a partir de _dades/llibres.json.

Ús:  python3 tools/generar.py

Genera:
  - llibres/<slug>/index.html   (una pàgina per llibre, amb Book + BreadcrumbList JSON-LD)
  - autors/<slug>/index.html    (una pàgina per autor, amb Person JSON-LD)
  - sitemap.xml
  - El bloc JSON-LD del catàleg i de l'Organization dins d'index.html (entre marcadors GEN)
"""
import hashlib, html, json, re, datetime, pathlib

ARREL = pathlib.Path(__file__).resolve().parent.parent
D = json.loads((ARREL / "_dades/llibres.json").read_text(encoding="utf-8"))
ED = D["editorial"]
for _b in D["llibres"]:  # video.actiu: false = vídeo amagat (es conserven les dades)
    if not (_b.get("video") or {}).get("actiu", True): _b.pop("video")
BASE = ED["url"].rstrip("/")
AUTORS = {a["slug"]: a for a in D["autors"]}
SECCIONS = {x["slug"]: x for x in D.get("seccions", [])}
AVUI = datetime.date.today().isoformat()
FONTS = ('<link rel="preconnect" href="https://fonts.googleapis.com" />\n'
         '  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />\n'
         '  <link href="https://fonts.googleapis.com/css2?family=Poppins:wght@500;600;700;800&family=Inter:wght@400&display=swap" rel="stylesheet" />')

e = lambda s: html.escape(s, quote=True).replace("&#x27;", "'")

def text_pla(s):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", s)).strip()

def resum(s, n=155):
    s = text_pla(s)
    if len(s) <= n:
        return s
    tall = s[:n].rsplit(" ", 1)[0].rstrip(",;:.")
    return tall + "…"

def isbn_guions(i):
    # 978-84-09-XXXXX-X (prefix d'agència espanyola 84-09, 5 dígits de títol)
    return f"{i[0:3]}-{i[3:5]}-{i[5:7]}-{i[7:12]}-{i[12]}" if len(i) == 13 else i

MESOS = ["gener", "febrer", "març", "abril", "maig", "juny", "juliol", "agost",
         "setembre", "octubre", "novembre", "desembre"]

def data_cat(d):
    """'2027-01-13' -> '13 de gener de 2027' (les dates parcials es deixen com estan)."""
    d = str(d)
    m = re.fullmatch(r"(\d{4})-(\d{2})-(\d{2})", d)
    if not m:
        return d
    mes = MESOS[int(m.group(2)) - 1]
    return f"{int(m.group(3))} {'d' + chr(39) if mes[0] in 'aeiou' else 'de '}{mes} de {m.group(1)}"

def jsonld(obj):
    return ('<script type="application/ld+json">\n'
            + json.dumps(obj, ensure_ascii=False, indent=2)
            + '\n</script>')

def org_schema():
    a = ED["adreca"]
    o = {
        "@context": "https://schema.org",
        "@type": "Organization",
        "@id": f"{BASE}/#organization",
        "name": ED["nom"],
        "alternateName": "Editorial Portantveus",
        "url": f"{BASE}/",
        "logo": f"{BASE}/img/logo-portantveus.png",
        "image": f"{BASE}/og-image.png",
        "description": "Editorial independent de contes, àlbums il·lustrats, novel·les i primeres lectures per a infants i joves d'autors catalans.",
        "email": ED["email"],
        "address": {"@type": "PostalAddress", "postalCode": a["codi_postal"],
                    "addressLocality": a["localitat"], "addressRegion": a["regio"],
                    "addressCountry": a["pais"]},
        "areaServed": "Catalunya",
        "knowsLanguage": "ca",
        "founder": [{"@id": f"{BASE}/autors/anna-godoy-lopez/#persona"},
                    {"@type": "Person", "name": "Arnau Güell Soler"}],
        "member": [{"@id": f"{BASE}/autors/{s}/#persona"} for s, a in AUTORS.items() if a.get("equip", True)],
    }
    if ED.get("xarxes"):
        o["sameAs"] = ED["xarxes"]
    return o

def te_pagina(a):
    return a.get("pagina", True)

def signatura(a):
    """Nom amb què l'autor signa els llibres (nom_signatura); si no n'hi ha, el nom complet."""
    return a.get("nom_signatura") or a["nom"]

def persona_ref(slug):
    a = AUTORS[slug]
    if not te_pagina(a):
        return {"@type": "Person", "name": signatura(a)}
    return {"@type": "Person", "@id": f"{BASE}/autors/{slug}/#persona",
            "name": signatura(a), "url": f"{BASE}/autors/{slug}/"}

def nom_autor(a):
    """Nom de l'autor enllaçat a la seva pàgina, o com a text si no en té."""
    return f'<a href="/autors/{a["slug"]}/">{e(signatura(a))}</a>' if te_pagina(a) else e(signatura(a))

def paragrafs(txt):
    return "".join(f"<p>{par.strip()}</p>" for par in txt.split("\n\n") if par.strip())

def llibre_schema(b, complet=True):
    url = f"{BASE}/llibres/{b['slug']}/"
    o = {"@type": "Book", "@id": f"{url}#llibre", "name": b["titol"], "url": url,
         "inLanguage": "ca", "genre": b["genere"],
         "image": f"{BASE}/img/llibre-{b['foto']}-1400.webp",
         "author": persona_ref(b["autor"]),
         "publisher": {"@id": f"{BASE}/#organization", "@type": "Organization", "name": ED["nom"]}}
    if b.get("isbn"): o["isbn"] = b["isbn"]
    if b.get("il_lustrador"): o["illustrator"] = persona_ref(b["il_lustrador"])
    if b.get("col_leccio"): o["isPartOf"] = {"@type": "BookSeries", "name": b["col_leccio"]}
    if complet:
        o["@context"] = "https://schema.org"
        o["description"] = b["descripcio"] or text_pla(b["sinopsi"])
    if b.get("data_publicacio"): o["datePublished"] = b["data_publicacio"]
    fmt = (b.get("format") or "").lower()
    if fmt:
        o["bookFormat"] = ("https://schema.org/Hardcover" if "dura" in fmt
                           else "https://schema.org/Paperback")
    if b.get("pagines"): o["numberOfPages"] = b["pagines"]
    if b.get("edat_min") or b.get("edat_max"):
        rang = f"{b.get('edat_min') or ''}-{b.get('edat_max') or ''}"
        o["typicalAgeRange"] = rang
        o["audience"] = {"@type": "PeopleAudience", "suggestedMinAge": b.get("edat_min"),
                         "suggestedMaxAge": b.get("edat_max")}
        o["audience"] = {k: v for k, v in o["audience"].items() if v}
    rv = b.get("reserva") or {}
    if rv.get("actiu") and not b.get("on_comprar"):
        of = {"@type": "Offer", "url": f"{url}#reserva",
              "availability": ("https://schema.org/PreOrder" if b.get("estat") == "properament"
                               else "https://schema.org/BackOrder" if b.get("sense_estoc")
                               else "https://schema.org/InStock"),
              "seller": {"@id": f"{BASE}/#organization"}}
        if b.get("data_publicacio"): of["availabilityStarts"] = str(b["data_publicacio"])
        if rv.get("preu"): of.update(price=str(rv["preu"]).replace(",", "."), priceCurrency="EUR")
        if rv.get("enviament"):
            of["shippingDetails"] = {"@type": "OfferShippingDetails",
                "shippingRate": {"@type": "MonetaryAmount", "value": str(rv["enviament"]).replace(",", "."), "currency": "EUR"},
                "shippingDestination": [{"@type": "DefinedRegion", "addressCountry": c} for c in ("ES", "PT")]}
        o["offers"] = of
    if b.get("on_comprar"):
        o["offers"] = [{"@type": "Offer", "url": x["url"], "seller": {"@type": "Organization", "name": x["nom"]},
                        "availability": "https://schema.org/InStock",
                        **({"price": x["preu"], "priceCurrency": "EUR"} if x.get("preu") else {})}
                       for x in b["on_comprar"]]
    return o

def cataleg_schema():
    return {"@context": "https://schema.org", "@type": "ItemList", "name": "Catàleg Portantveus",
            "itemListElement": [{"@type": "ListItem", "position": i + 1,
                                 "url": f"{BASE}/llibres/{b['slug']}/",
                                 "item": llibre_schema(b, complet=False)}
                                for i, b in enumerate(D["llibres"])]}

def breadcrumb(items):
    return {"@context": "https://schema.org", "@type": "BreadcrumbList",
            "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": n, "item": u}
                                for i, (n, u) in enumerate(items)]}

CSS = """
*,*::before,*::after{box-sizing:border-box;margin:0;padding:0}
:root{--cream:#FFFFFF;--offwhite:#FAF9F7;--ink:#3D3D3D;--sepia:#6B6B6B;--gold:#F5BE60;--orange:#F0821F;--rust:#E15A1D;--red:#D9432A;--muted:#6B6B6B;--border:#ECE7DF}
body{background:var(--cream);color:var(--ink);font-family:'Inter','Poppins',sans-serif;font-size:17px;line-height:1.75}
h1,h2,h3{font-family:'Poppins',sans-serif;font-weight:700;line-height:1.15}
a{color:var(--rust)}
nav{position:sticky;top:0;z-index:100;display:flex;justify-content:space-between;align-items:center;padding:1rem 3rem;background:rgba(255,255,255,.95);backdrop-filter:blur(8px);border-bottom:1px solid var(--border)}
.nav-logo img{height:42px;width:auto;display:block}
.nav-links{display:flex;gap:2.5rem;list-style:none}
.nav-links a{font-family:'Poppins',sans-serif;font-weight:500;font-size:.72rem;letter-spacing:.14em;text-transform:uppercase;text-decoration:none;color:var(--muted)}
.nav-links a:hover{color:var(--rust)}
.container{max-width:1100px;margin:0 auto;padding:0 3rem}
.label{font-family:'Poppins',sans-serif;font-weight:600;font-size:.68rem;letter-spacing:.2em;text-transform:uppercase;color:var(--rust)}
.molles{font-family:'Poppins',sans-serif;font-size:.75rem;color:var(--muted);padding:2rem 0 0}
nav.molles{position:static;display:block;background:none;backdrop-filter:none;border:0;z-index:auto;padding:2rem 0 0}
.molles ol{list-style:none;display:flex;flex-wrap:wrap;gap:.4rem}
.molles li+li::before{content:'›';margin-right:.4rem}
.molles a{color:var(--muted);text-decoration:none}.molles a:hover{color:var(--rust)}
.fitxa{display:grid;grid-template-columns:1.1fr 1fr;gap:4rem;padding:3rem 0 5rem;align-items:start}
.fitxa-img{border-radius:18px;overflow:hidden;background:var(--ink);aspect-ratio:3/2}
.fitxa-img img{width:100%;height:100%;object-fit:cover;display:block}
h1.titol{font-size:clamp(2rem,3.6vw,3rem);margin:.6rem 0 .8rem}
.autoria{font-family:'Poppins',sans-serif;font-weight:500;font-size:.85rem;color:var(--sepia);margin-bottom:2rem}
.autoria a{color:var(--ink)}
.sinopsi p{margin-bottom:1rem}
h2.sub{font-size:1.3rem;margin:2.5rem 0 1rem}
dl.dades{display:grid;grid-template-columns:auto 1fr;gap:.5rem 1.5rem;font-size:.95rem}
dl.dades dt{font-family:'Poppins',sans-serif;font-weight:600;font-size:.68rem;letter-spacing:.15em;text-transform:uppercase;color:var(--muted);padding-top:.3rem}
.comprar{background:var(--offwhite);border:1px solid var(--border);border-radius:16px;padding:1.5rem;margin-top:2rem;font-size:.95rem}
.comprar ul{list-style:none;display:flex;flex-wrap:wrap;gap:.8rem;margin-top:.8rem}
.btn{display:inline-block;font-family:'Poppins',sans-serif;font-weight:600;font-size:.75rem;letter-spacing:.12em;text-transform:uppercase;text-decoration:none;color:#fff;background:linear-gradient(135deg,var(--rust),var(--orange));padding:.8rem 1.6rem;border-radius:50px}
.altres{background:var(--offwhite);padding:4rem 0 5rem}
.altres h2{font-size:1.8rem;margin-bottom:2rem}
.graella{display:grid;grid-template-columns:repeat(auto-fill,minmax(220px,1fr));gap:1.8rem}
.mini{display:block;text-decoration:none;color:var(--ink);background:#fff;border:1px solid var(--border);border-radius:14px;overflow:hidden;transition:transform .3s,box-shadow .3s}
.mini:hover{transform:translateY(-4px);box-shadow:0 14px 40px rgba(61,61,61,.12)}
.mini img{width:100%;height:auto;aspect-ratio:3/2;object-fit:cover;display:block}
.mini span{display:block;padding:1rem 1.1rem;font-family:'Poppins',sans-serif;font-weight:600;font-size:.95rem;line-height:1.3}
.mini small{display:block;font-family:'Poppins',sans-serif;font-weight:600;font-size:.6rem;letter-spacing:.18em;text-transform:uppercase;color:var(--rust);margin-bottom:.3rem}
.persona{display:grid;grid-template-columns:320px 1fr;gap:4rem;padding:3rem 0 5rem;align-items:start}
.persona img{width:100%;height:auto;border-radius:16px;display:block}
.persona-inicials{aspect-ratio:3/4;border-radius:16px;background:linear-gradient(135deg,var(--gold),var(--rust));display:flex;align-items:center;justify-content:center;font-family:'Poppins',sans-serif;font-weight:700;font-size:4.5rem;letter-spacing:.06em;color:rgba(255,255,255,.92)}
.persona-bio p{margin-bottom:1rem}
.persona-foto{margin:0}
.credit-foto{font-family:'Poppins',sans-serif;font-size:.68rem;letter-spacing:.06em;color:var(--muted);margin-top:.5rem}
.fitxa-img.paper{background:#FAF9F7;border:1px solid var(--border)}
.fitxa-esq{display:grid;gap:2.5rem}
.fitxa-video{width:100%;max-width:340px;margin:0 auto}
.fitxa-video video{display:block;width:100%;height:auto;border-radius:18px;background:var(--ink)}
.fitxa-video figcaption{font-family:'Poppins',sans-serif;font-size:.75rem;color:var(--muted);text-align:center;margin-top:.7rem}
.reserva{scroll-margin-top:90px;background:var(--offwhite);border:1px solid var(--border);border-radius:18px;padding:2rem;margin-top:2.5rem;position:relative;overflow:hidden}
.reserva::before{content:'';position:absolute;inset:0 0 auto 0;height:5px;background:linear-gradient(90deg,var(--gold),var(--orange),var(--rust),var(--red))}
.reserva h2{font-size:1.45rem;margin:.4rem 0 .5rem}
.reserva .data-sortida{display:inline-flex;align-items:center;gap:.5rem;font-family:'Poppins',sans-serif;font-weight:600;font-size:.8rem;color:var(--rust);background:#fff;border:1px solid var(--border);border-radius:50px;padding:.35rem .9rem;margin-bottom:.8rem}
.reserva .data-sortida::before{content:'';width:8px;height:8px;border-radius:50%;background:var(--rust)}
.reserva .preu{display:flex;flex-wrap:wrap;align-items:baseline;gap:.3rem 1.2rem;margin:.2rem 0 .8rem;font-size:.9rem;color:var(--sepia)}
.reserva .preu strong{font-family:'Poppins',sans-serif;font-weight:700;font-size:1.7rem;color:var(--ink)}
.reserva .preu strong small{font-size:.7rem;font-weight:600;letter-spacing:.14em;color:var(--muted);margin-left:.3rem}
.reserva .nota{font-size:.88rem;color:var(--sepia);margin-bottom:1.4rem}
.form{display:grid;grid-template-columns:1fr 1fr;gap:1rem 1.1rem}
.form .ple{grid-column:1/-1}
.form .adreca{display:contents}
.form label,.form legend{display:block;font-family:'Poppins',sans-serif;font-weight:600;font-size:.68rem;letter-spacing:.14em;text-transform:uppercase;color:var(--muted);margin-bottom:.35rem}
.form input[type=text],.form input[type=email],.form input[type=tel],.form input[type=number],.form select,.form textarea{width:100%;font:inherit;font-size:.95rem;color:var(--ink);background:#fff;border:1px solid #D9D2C7;border-radius:10px;padding:.65rem .8rem;transition:border-color .2s,box-shadow .2s}
.form textarea{min-height:5.5rem;resize:vertical}
.form input:focus,.form select:focus,.form textarea:focus{outline:none;border-color:var(--orange);box-shadow:0 0 0 3px rgba(240,130,31,.18)}
.form fieldset{border:0}
.opcions{display:flex;flex-wrap:wrap;gap:.6rem}
.opcions label{display:flex;align-items:center;gap:.5rem;margin:0;font-family:'Inter',sans-serif;font-weight:400;font-size:.95rem;letter-spacing:0;text-transform:none;color:var(--ink);background:#fff;border:1px solid #D9D2C7;border-radius:50px;padding:.45rem 1rem;cursor:pointer}
.opcions label:has(input:checked){border-color:var(--rust);background:#FFF4EC}
.opcions input{accent-color:var(--rust)}
.form .consent{display:flex;gap:.6rem;align-items:flex-start;font-family:'Inter',sans-serif;font-weight:400;font-size:.82rem;letter-spacing:0;text-transform:none;color:var(--sepia);line-height:1.5}
.form .consent input{margin-top:.25rem;accent-color:var(--rust)}
.form .mel{position:absolute;left:-9999px}
.form button{justify-self:start;border:0;cursor:pointer;white-space:nowrap}
.form button[disabled]{opacity:.6;cursor:wait}
.form-estat{grid-column:1/-1;font-size:.9rem}
.form .ajuda{display:block;font-size:.78rem;line-height:1.4;color:var(--sepia);margin-top:.35rem}
.form-estat.error{color:var(--red)}
.gracies{text-align:center;padding:1.5rem .5rem}
.gracies strong{display:block;font-family:'Poppins',sans-serif;font-size:1.3rem;margin-bottom:.4rem}
[hidden]{display:none!important}
@media (max-width:600px){.form{grid-template-columns:1fr}.reserva{padding:1.4rem}}
.nav-cistella{position:relative;display:inline-flex;align-items:center}
.nav-cistella svg{width:22px;height:22px;display:block}
.nav-cistella [data-cistella-n]{position:absolute;top:-8px;right:-10px;min-width:18px;height:18px;padding:0 5px;border-radius:9px;background:var(--rust);color:#fff;font-family:'Poppins',sans-serif;font-weight:700;font-size:.62rem;letter-spacing:0;line-height:18px;text-align:center}
.afegir{display:flex;flex-wrap:wrap;align-items:flex-end;gap:1rem;margin-top:.4rem}
.afegir label{display:block;font-family:'Poppins',sans-serif;font-weight:600;font-size:.68rem;letter-spacing:.14em;text-transform:uppercase;color:var(--muted);margin-bottom:.35rem}
.afegir input{width:5.5rem;font:inherit;font-size:.95rem;color:var(--ink);background:#fff;border:1px solid #D9D2C7;border-radius:10px;padding:.6rem .8rem}
.afegir button{border:0;cursor:pointer}
.afegit{margin-top:1rem;font-size:.95rem}
.afegit strong{color:var(--rust)}
.cistella{padding:2rem 0 5rem}
.cistella h1{font-size:clamp(2rem,3.6vw,2.8rem);margin:.6rem 0 2rem}
.cistella-graella{display:grid;grid-template-columns:1.2fr 1fr;gap:3rem;align-items:start}
.linies{list-style:none;border-top:1px solid var(--border)}
.linia{display:grid;grid-template-columns:96px 1fr auto;gap:1.1rem;align-items:center;padding:1.1rem 0;border-bottom:1px solid var(--border)}
.linia img{width:96px;height:64px;object-fit:cover;border-radius:8px;display:block}
.linia a.t{font-family:'Poppins',sans-serif;font-weight:600;color:var(--ink);text-decoration:none;line-height:1.3;display:block}
.linia a.t:hover{color:var(--rust)}
.linia .pu{font-size:.85rem;color:var(--sepia)}
.quant{display:inline-flex;align-items:center;border:1px solid #D9D2C7;border-radius:50px;background:#fff;margin-top:.4rem}
.quant button{border:0;background:none;width:2rem;height:2rem;font-size:1.1rem;cursor:pointer;color:var(--ink)}
.quant span{min-width:1.6rem;text-align:center;font-family:'Poppins',sans-serif;font-weight:600;font-size:.9rem}
.linia .sub{font-family:'Poppins',sans-serif;font-weight:700;text-align:right}
.linia .treu{display:block;margin-top:.3rem;border:0;background:none;color:var(--muted);font-size:.78rem;text-decoration:underline;cursor:pointer}
.totals{margin-top:1.4rem;display:grid;grid-template-columns:1fr auto;gap:.4rem 1rem;font-size:.95rem}
.totals .tot{font-family:'Poppins',sans-serif;font-weight:700;font-size:1.3rem;padding-top:.5rem;border-top:1px solid var(--border)}
.totals small{grid-column:1/-1;color:var(--sepia);font-size:.82rem}
.buida{background:var(--offwhite);border:1px solid var(--border);border-radius:16px;padding:2rem;text-align:center}
.buida p{margin-bottom:1.2rem}
.buida p:last-child{margin-bottom:0}
.mes-llibres{margin-top:4.5rem;padding-top:3rem;border-top:1px solid var(--border)}
.mes-llibres h2{font-size:1.6rem;margin:.4rem 0 1.8rem}
.cat-graella{list-style:none;display:grid;grid-template-columns:repeat(auto-fill,minmax(210px,1fr));gap:1.6rem}
.cat-llibre{display:flex;flex-direction:column;background:#fff;border:1px solid var(--border);border-radius:14px;overflow:hidden;transition:box-shadow .3s,border-color .3s}
.cat-llibre:hover{box-shadow:0 14px 40px rgba(61,61,61,.1)}
.cat-llibre.dins{border-color:var(--orange)}
.cat-llibre img{width:100%;height:auto;aspect-ratio:3/2;object-fit:cover;display:block}
.cat-cos{display:flex;flex-direction:column;flex:1;padding:1rem 1.1rem 1.2rem}
.cat-cos small{font-family:'Poppins',sans-serif;font-weight:600;font-size:.6rem;letter-spacing:.18em;text-transform:uppercase;color:var(--rust);margin-bottom:.3rem}
.cat-cos a.t{font-family:'Poppins',sans-serif;font-weight:600;font-size:.95rem;line-height:1.3;color:var(--ink);text-decoration:none}
.cat-cos a.t:hover{color:var(--rust)}
.cat-preu{font-family:'Poppins',sans-serif;font-weight:700;font-size:1.05rem;margin:.5rem 0 1rem}
.cat-preu em{font-style:normal;font-weight:500;font-size:.8rem;color:var(--sepia)}
.cat-cos .btn{margin-top:auto;align-self:flex-start;font-size:.66rem;padding:.65rem 1.1rem}
.btn-linia{background:#fff;color:var(--rust);border:1.5px solid var(--rust);cursor:pointer;transition:background .2s,color .2s}
.btn-linia:hover{background:var(--rust);color:#fff}
.cat-estat{font-size:.82rem;color:var(--rust);margin-top:.6rem}
@media (max-width:900px){.cistella-graella{grid-template-columns:1fr}}
@media (max-width:480px){.linia{grid-template-columns:72px 1fr auto}.linia img{width:72px;height:48px}}
footer.peu{background:var(--ink);color:rgba(255,255,255,.65);padding:3rem 0;font-size:.9rem}
footer.peu .container{display:flex;justify-content:space-between;gap:2rem;flex-wrap:wrap}
footer.peu a{color:var(--gold);text-decoration:none}
footer.peu small{font-family:'Poppins',sans-serif;font-size:.65rem;letter-spacing:.1em;color:rgba(255,255,255,.35)}
@media (max-width:900px){.fitxa,.persona{grid-template-columns:1fr;gap:2rem}.persona img,.persona-inicials,.persona-foto{max-width:320px}}
@media (max-width:900px){.amb-video{gap:0}.amb-video .fitxa-esq,.amb-video .fitxa-text{display:contents}.amb-video .fitxa-img{margin-bottom:2rem}.amb-video .fitxa-video{order:1;margin-top:1.5rem}.amb-video .sinopsi~*{order:2}}
@media (max-width:600px){nav{padding:1rem 1.5rem}.nav-links{gap:1.1rem}.nav-links a{font-size:.62rem}.container{padding:0 1.25rem}}
.nav-links a{white-space:nowrap}
@media (max-width:480px){nav{padding:.8rem 1rem}.nav-links{gap:.9rem}.nav-links a{letter-spacing:.08em}.nav-links li:first-child{display:none}}
"""

def relatiu(doc, prefix="../../"):
    """Converteix rutes absolutes del lloc (/img/..., /llibres/...) en relatives, perquè les
    pàgines funcionin també en previsualitzacions locals que no serveixen des de l'arrel."""
    doc = re.sub(r'(href|src|poster)="/(?!/)', lambda m: f'{m.group(1)}="{prefix}', doc)
    doc = re.sub(r'(srcset="[^"]*)', lambda m: re.sub(r'(^srcset="|, )/(?!/)', lambda n: n.group(1) + prefix, m.group(1)), doc)
    return doc

# ── Versionat d'estàtics (cache busting) ──────────────────────────────────────
# Cada referència a una imatge/icona local rep "?v=<hash del contingut>". Si el fitxer
# canvia, canvia l'URL i navegadors i Cloudflare el tornen a descarregar a l'instant;
# si no canvia, l'URL és la mateixa i es pot fer servir la còpia en cache.
EXT_VERSIONADES = ("webp", "png", "jpg", "jpeg", "gif", "svg", "ico", "css", "js", "mp4")
_RE_ACTIU = re.compile(
    r'(?P<url>(?:https://portantveus\.cat)?[^\s"\',?#]*\.(?:' + "|".join(EXT_VERSIONADES) + r'))(?:\?v=[0-9a-f]+)?(?=[\s,]|$)')
_hashos = {}

def _hash_fitxer(path):
    if path not in _hashos:
        _hashos[path] = hashlib.sha1(path.read_bytes()).hexdigest()[:10] if path.is_file() else None
    return _hashos[path]

def versionar(doc, fitxer_html):
    """Afegeix ?v=hash a src, srcset, href i content (og:image...) que apuntin a fitxers del lloc."""
    carpeta = fitxer_html.parent
    def una(url):
        if url.startswith("https://portantveus.cat/"):
            fisic = ARREL / url[len("https://portantveus.cat/"):]
        elif url.startswith("/"):
            fisic = ARREL / url.lstrip("/")
        elif "://" in url or url.startswith("//"):
            return None
        else:
            fisic = (carpeta / url).resolve()
        return _hash_fitxer(fisic)
    def atribut(m):
        valor = _RE_ACTIU.sub(lambda u: u.group("url") + (f"?v={h}" if (h := una(u.group("url"))) else ""), m.group(2))
        return f'{m.group(1)}="{valor}"'
    return re.sub(r'\b(src|srcset|href|content|poster)="([^"]*)"', atribut, doc)

SCRIPT_LOCAL = '<script>/* Previsualització local (file://): els enllaços a carpetes obren el seu index.html */if(location.protocol==="file:")document.querySelectorAll("a[href]").forEach(function(a){var h=a.getAttribute("href");if(!/^[a-z]+:|^\\/\\//i.test(h)){var m=h.match(/^([^#?]*)(.*)$/);if(m[1]===""&&h!=="")return;if(m[1]===""||m[1].slice(-1)==="/")a.setAttribute("href",(m[1]||"./")+"index.html"+m[2]);}});</script>'

def escriure(path, doc):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(versionar(doc, path), encoding="utf-8")

def pagina(titol, descripcio, canonical, og_img, og_alt, cos, schemas, og_type="website", prefix="../../", robots="index, follow"):
    return relatiu(_pagina(titol, descripcio, canonical, og_img, og_alt, cos, schemas, og_type, robots), prefix)

ICONA_CISTELLA = ('<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
                  '<path d="M5 8h14l-1.2 11.2a2 2 0 0 1-2 1.8H8.2a2 2 0 0 1-2-1.8z"/><path d="M9 8V6.5a3 3 0 0 1 6 0V8"/></svg>')

def enllac_cistella(href):
    return (f'<li><a href="{href}" class="nav-cistella" aria-label="Cistella de la compra">{ICONA_CISTELLA}'
            '<span data-cistella-n hidden>0</span></a></li>')

def _pagina(titol, descripcio, canonical, og_img, og_alt, cos, schemas, og_type="website", robots="index, follow"):
    sch = "\n  ".join(jsonld(s) for s in schemas)
    return f"""<!DOCTYPE html>
<html lang="ca">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{e(titol)}</title>
  <meta name="description" content="{e(descripcio)}" />
  <meta name="robots" content="{robots}" />
  <meta name="theme-color" content="#E15A1D" />
  <link rel="canonical" href="{canonical}" />
  <meta property="og:type" content="{og_type}" />
  <meta property="og:site_name" content="Portantveus" />
  <meta property="og:title" content="{e(titol)}" />
  <meta property="og:description" content="{e(descripcio)}" />
  <meta property="og:url" content="{canonical}" />
  <meta property="og:image" content="{og_img}" />
  <meta property="og:image:width" content="1200" />
  <meta property="og:image:height" content="630" />
  <meta property="og:image:alt" content="{e(og_alt)}" />
  <meta property="og:locale" content="ca_ES" />
  <meta name="twitter:card" content="summary_large_image" />
  <meta name="twitter:title" content="{e(titol)}" />
  <meta name="twitter:description" content="{e(descripcio)}" />
  <meta name="twitter:image" content="{og_img}" />
  {FONTS}
  <link rel="icon" href="/favicon.ico" sizes="any" />
  <link rel="icon" type="image/png" sizes="32x32" href="/favicon-32.png" />
  <link rel="apple-touch-icon" sizes="180x180" href="/apple-touch-icon.png" />
  {sch}
  <style>{CSS}</style>
</head>
<body>
  <nav>
    <a href="/" class="nav-logo"><img src="/img/logo-curt.webp" alt="Portantveus — tornar a l'inici" width="63" height="42" /></a>
    <ul class="nav-links">
      <li><a href="/#projecte">El projecte</a></li>
      <li><a href="/#projectes">Publicacions</a></li>
      <li><a href="/#equip">L'equip</a></li>
      <li><a href="/#contacte">Contacte</a></li>
      {enllac_cistella("/cistella/")}
    </ul>
  </nav>
  <main>
{cos}
  </main>
  <footer class="peu">
    <div class="container">
      <p>Editorial Portantveus · {e(ED['adreca']['codi_postal'])} {e(ED['adreca']['localitat'])} · <a href="mailto:{ED['email']}">{ED['email']}</a><br>Els nostres events a: <a href="https://www.activapp.cat" target="_blank" rel="noopener">www.activapp.cat</a><br>Un projecte de <a href="https://ccdeltae.cat" target="_blank" rel="noopener">Consulting Color Deltae S.L.</a></p>
      <small>{datetime.date.today().year} Editorial Portantveus · Editorial independent en llengua catalana</small>
    </div>
  </footer>
  <script src="/cistella.js" defer></script>
  {SCRIPT_LOCAL}
</body>
</html>
"""

def targeta(b):
    return (f'<a class="mini" href="/llibres/{b["slug"]}/">'
            f'<img src="/img/llibre-{b["foto"]}-800.webp" alt="{e(b["alt"])}" width="800" height="533" loading="lazy" />'
            f'<span><small>{e(b["genere"])}</small>{e(b["titol"])}</span></a>')

def molles(items):
    lis = "".join(f'<li><a href="{u}">{e(n)}</a></li>' if u else f'<li aria-current="page">{e(n)}</li>'
                  for n, u in items)
    return f'<nav class="molles" aria-label="Ruta de navegació"><ol>{lis}</ol></nav>'

def camps_adreca(obligatori=True):
    """Carrer, codi postal i població en camps separats (formulari de reserva i cistella).
    El codi postal admet els formats de la península: 08737, 1000-001 (Portugal) i AD500 (Andorra)."""
    req = " required" if obligatori else ""
    return (f'<div class="ple"><label for="f-carrer">Carrer i número *</label><input id="f-carrer" type="text" name="Carrer" autocomplete="address-line1" placeholder="Carrer, número, pis i porta"{req} /></div>'
            f'<div><label for="f-cp">Codi postal *</label><input id="f-cp" type="text" name="Codi postal" autocomplete="postal-code" maxlength="8" pattern="[0-9]{{5}}|[0-9]{{4}}-?[0-9]{{3}}|[Aa][Dd][0-9]{{3}}" title="Escriu un codi postal vàlid, per exemple 08737"{req} /></div>'
            f'<div><label for="f-poblacio">Població *</label><input id="f-poblacio" type="text" name="Població" autocomplete="address-level2"{req} /></div>')

def bloc_reserva(b, url):
    """Formulari de reserva (abans de la data de sortida) i de compra (després).
    S'envia a l'endpoint de 'formulari' de l'editorial (per defecte FormSubmit, que reenvia
    cada sol·licitud per correu). El text canvia sol el dia de la sortida, al navegador."""
    rv = b["reserva"]
    data = str(b.get("data_publicacio") or "")
    endpoint = ED.get("formulari") or f"https://formsubmit.co/{ED['email']}"
    endpoint_ajax = endpoint.replace("formsubmit.co/", "formsubmit.co/ajax/", 1)
    env = str(rv.get("enviament") or "")
    zona = rv.get("enviament_zona") or ""
    assumpte_env = e("Enviament: " + b["titol"])
    nota_env = (", per a altres destinacions envieu-nos un "
                f'<a href="mailto:{ED["email"]}?subject={assumpte_env}">correu</a>'
                if rv.get("altres_destinacions_correu") else "")
    preu = ""
    if rv.get("preu") or env:
        preu = ('<p class="preu">'
                + (f'<strong>{e(str(rv["preu"]))} €<small>PVP</small></strong>' if rv.get("preu") else "")
                + (f'<span>Enviament a domicili: {e(env)} €{" (" + e(zona) + nota_env + ")" if zona else ""}</span>' if env else "")
                + "</p>")
    sense_estoc = bool(b.get("sense_estoc"))
    a_la_venda = not (data or b.get("estat") == "properament" or sense_estoc)
    # recollida: false = només enviament a domicili (sense opció de recollida en mà)
    amb_recollida = rv.get("recollida") is not False
    recollida = rv.get("recollida") or f"Recollida en mà ({ED['adreca']['localitat']})"
    fins = rv.get("recollida_fins") or ""
    etiqueta_env = "Enviament a domicili" + (f" (+{e(env)} €" + (f", {e(zona)})" if zona else ")") if env else "")
    titol = b["titol"]
    if a_la_venda:
        tipus = '<input type="hidden" name="Tipus" value="Compra" />'
    elif sense_estoc:
        tipus = '<input type="hidden" name="Tipus" value="Reserva (sense estoc)" />'
    else:
        tipus = """<fieldset class="ple">
                <legend>Què vols fer?</legend>
                <div class="opcions">
                  <label data-abans><input type="radio" name="Tipus" value="Reserva" checked /> Reservar-lo</label>
                  <label><input type="radio" name="Tipus" value="Compra" /> Comprar-lo</label>
                </div>
              </fieldset>"""
    if amb_recollida:
        entrega = f"""<fieldset class="ple">
                <legend>Com el vols rebre? *</legend>
                <div class="opcions">
                  <label{f' data-recollida-fins="{e(fins)}"' if fins else ''}><input type="radio" name="Entrega" value="{e(recollida)}" checked /> {e(recollida)}</label>
                  <label><input type="radio" name="Entrega" value="Enviament a domicili" /> {etiqueta_env}</label>
                </div>
              </fieldset>
              <div class="adreca" data-adreca hidden>{camps_adreca(False)}</div>"""
    else:
        entrega = f"""<input type="hidden" name="Entrega" value="Enviament a domicili" />
              {camps_adreca()}"""
    bloc = _bloc_reserva_html(**locals())
    if a_la_venda:  # ja a la venda: només el text de compra, sense dependre del JavaScript
        cos, sep, js = bloc.partition("<script>")
        cos = re.sub(r"<span data-abans>.*?</span>", "", cos, flags=re.S).replace("<span data-despres hidden>", "<span>")
        bloc = cos + sep + js
    return bloc

def _bloc_reserva_html(b, url, rv, data, endpoint, endpoint_ajax, env, zona, preu, recollida, fins,
                       etiqueta_env, titol, tipus, entrega, a_la_venda, amb_recollida, sense_estoc=False, **_):
    return f"""<section class="reserva" id="reserva" data-sortida="{e(data)}"{' data-a-la-venda' if a_la_venda else ''} aria-labelledby="reserva-titol">
            <span class="label">Exemplars en paper</span>
            <h2 id="reserva-titol"><span data-abans>Reserva el teu exemplar</span><span data-despres hidden>Demana el teu exemplar</span></h2>
            {f'<p class="data-sortida"><span data-abans>A la venda el {e(data_cat(data))}</span><span data-despres hidden>Ja a la venda</span></p>' if data else '<p class="data-sortida">Ara mateix sense estoc</p>' if sense_estoc else ''}
            {preu}
            <p class="nota"><span data-abans>{"Reserva'l i t'avisem quan estigui disponible." if sense_estoc else "Omple el formulari i et reservarem un exemplar: el rebràs a partir del dia de la sortida."}</span><span data-despres hidden>Omple el formulari i te'l farem arribar.</span> No has de pagar res ara: et respondrem per correu per confirmar-ho i explicar-te com fer el pagament.</p>
            <form class="form" action="{e(endpoint)}" method="POST" data-ajax="{e(endpoint_ajax)}" novalidate>
              <input type="hidden" name="_subject" value="{e(('Nova reserva (sense estoc): ' if sense_estoc else 'Nova sol·licitud: ') + titol)}" />
              <input type="hidden" name="_template" value="table" />
              <input type="hidden" name="_captcha" value="false" />
              <input type="hidden" name="_next" value="{url}?gracies=1#reserva" />
              <input type="hidden" name="Llibre" value="{e(titol)}" />
              <input type="text" name="_honey" class="mel" tabindex="-1" autocomplete="off" aria-hidden="true" />
              {tipus}
              <div><label for="f-nom">Nom i cognoms *</label><input id="f-nom" type="text" name="Nom" autocomplete="name" required /></div>
              <div><label for="f-email">Correu electrònic *</label><input id="f-email" type="email" name="email" autocomplete="email" required /></div>
              <div><label for="f-tel">Telèfon *</label><input id="f-tel" type="tel" name="Telèfon" autocomplete="tel" required aria-describedby="f-tel-ajuda" /><small class="ajuda" id="f-tel-ajuda" data-tel-ajuda{' hidden' if amb_recollida else ''}>El necessitem perquè l'empresa de missatgeria pugui contactar amb tu per fer l'entrega.</small></div>
              <div><label for="f-num">Exemplars *</label><input id="f-num" type="number" name="Exemplars" min="1" max="50" value="1" required /></div>
              {entrega}
              <div class="ple"><label for="f-msg">Comentaris</label><textarea id="f-msg" name="Comentaris" placeholder="Si és per regalar, si en vols més d'un… explica'ns el que vulguis."></textarea></div>
              <label class="consent ple"><input type="checkbox" name="Consentiment" value="Sí" required /> <span>Accepto que l'editorial Portantveus faci servir aquestes dades només per gestionar aquesta sol·licitud i posar-se en contacte amb mi. No les cedirem a ningú. Pots demanar que les esborrem escrivint a <a href="mailto:{ED['email']}">{ED['email']}</a>.</span></label>
              <button class="btn" type="submit"><span data-abans>Envia la reserva</span><span data-despres hidden>Envia la comanda</span></button>
              <p class="form-estat" role="status" aria-live="polite"></p>
            </form>
            <div class="gracies" hidden><strong>Gràcies! Hem rebut la teva sol·licitud.</strong><p>Aviat et respondrem a <span data-correu>el teu correu</span> per confirmar-la.</p></div>
          </section>
          <script>
(function(){{
  var s=document.getElementById("reserva");if(!s)return;
  var f=s.querySelector("form"),estat=s.querySelector(".form-estat"),gr=s.querySelector(".gracies");
  var d=s.dataset.sortida,avui=new Date(),ja=s.hasAttribute("data-a-la-venda")||(d&&avui>=new Date(d+"T00:00:00"));
  if(ja){{s.querySelectorAll("[data-abans]").forEach(function(x){{x.hidden=true}});s.querySelectorAll("[data-despres]").forEach(function(x){{x.hidden=false}});var c=f.querySelector('input[value="Compra"]');if(c)c.checked=true;}}
  var rec=s.querySelector("[data-recollida-fins]");
  if(rec){{var lim=new Date(rec.dataset.recollidaFins+"T23:59:59");if(avui>lim){{rec.hidden=true;f.querySelector('input[value="Enviament a domicili"]').checked=true;}}}}
  var adreca=s.querySelector("[data-adreca]");
  if(adreca){{var camps=adreca.querySelectorAll("input");
  var telA=s.querySelector("[data-tel-ajuda]");
  var actualitza=function(){{var env=f.querySelector('input[name="Entrega"]:checked').value.indexOf("Enviament")===0;adreca.hidden=!env;camps.forEach(function(x){{x.required=env;x.disabled=!env}});telA.hidden=!env;}};
  actualitza();f.addEventListener("change",actualitza);}}
  if(/[?&]gracies=1/.test(location.search)){{f.hidden=true;gr.hidden=false;}}
  f.addEventListener("submit",function(ev){{
    ev.preventDefault();
    if(!f.checkValidity()){{f.reportValidity();return;}}
    if(f._honey.value)return;
    var btn=f.querySelector("button");btn.disabled=true;estat.className="form-estat";estat.textContent="Enviant…";
    var dades={{}};new FormData(f).forEach(function(v,k){{dades[k]=v}});
    fetch(f.dataset.ajax,{{method:"POST",headers:{{"Content-Type":"application/json","Accept":"application/json"}},body:JSON.stringify(dades)}})
      .then(function(r){{return r.json().then(function(j){{if(!r.ok||j.success===false||j.success==="false")throw j;}})}})
      .then(function(){{f.hidden=true;gr.querySelector("[data-correu]").textContent=dades.email;gr.hidden=false;}})
      .catch(function(){{btn.disabled=false;estat.className="form-estat error";estat.innerHTML='No s\\'ha pogut enviar. Torna-ho a provar o escriu-nos a <a href="mailto:{ED['email']}">{ED['email']}</a>.';}});
  }});
}})();
</script>"""

def bloc_compra(b):
    """Llibres ja a la venda: botó «Afegeix a la cistella» (la comanda es fa a /cistella/)."""
    rv = b["reserva"]
    env = str(rv.get("enviament") or "")
    zona = rv.get("enviament_zona") or ""
    nota_env = (", per a altres destinacions escriu-nos a "
                f'<a href="mailto:{ED["email"]}?subject={e("Enviament: " + b["titol"])}">{ED["email"]}</a>'
                if rv.get("altres_destinacions_correu") else "")
    return f"""<section class="reserva" id="reserva" aria-labelledby="reserva-titol">
            <span class="label">Exemplars en paper</span>
            <h2 id="reserva-titol">Demana el teu exemplar</h2>
            <p class="preu"><strong>{e(str(rv["preu"]))} €<small>PVP</small></strong>{f'<span>Enviament a domicili: {e(env)} € per comanda{" (" + e(zona) + nota_env + ")" if zona else ""}</span>' if env else ""}</p>
            <p class="nota">Afegeix-lo a la cistella i, si vols, hi pots posar altres llibres de Portantveus. Quan acabis, omple les dades d'enviament: no has de pagar res ara, et respondrem per correu per confirmar la comanda i explicar-te com fer el pagament.</p>
            <form class="afegir" data-afegir="{e(b['slug'])}">
              <div><label for="f-q">Exemplars</label><input id="f-q" type="number" name="q" min="1" max="50" value="1" /></div>
              <button class="btn" type="submit">Afegeix a la cistella</button>
            </form>
            <p class="afegit" data-afegit hidden role="status"><strong data-n>Afegit</strong> a la cistella. <a href="/cistella/">Veure la cistella i fer la comanda →</a></p>
            <noscript><p class="nota">Per fer la comanda cal JavaScript. També ens pots escriure a <a href="mailto:{ED['email']}?subject={e('Comanda: ' + b['titol'])}">{ED['email']}</a>.</p></noscript>
          </section>"""

def a_la_venda_amb_cistella(b):
    rv = b.get("reserva") or {}
    return bool(rv.get("actiu") and rv.get("preu") and not b.get("data_publicacio") and b.get("estat") != "properament"
                and not b.get("sense_estoc"))

def bloc_video(b):
    v = b.get("video")
    if not v: return ""
    return f"""
          <figure class="fitxa-video">
            <video controls playsinline preload="none" poster="/img/{v['poster']}" width="{v['mida'][0]}" height="{v['mida'][1]}" aria-label="{e(v['titol'])}">
              <source src="/img/{v['fitxer']}" type="video/mp4" />
            </video>
            <figcaption>{e(v['peu'])}</figcaption>
          </figure>"""

def video_schema(b, url):
    v = b["video"]
    return {"@context": "https://schema.org", "@type": "VideoObject", "@id": f"{url}#video",
            "name": v["titol"], "description": v["descripcio"], "inLanguage": "ca",
            "thumbnailUrl": f"{BASE}/img/{v['poster']}", "contentUrl": f"{BASE}/img/{v['fitxer']}",
            "uploadDate": v["data"], "duration": f"PT{v['segons']}S",
            "about": {"@id": f"{url}#llibre"}, "publisher": {"@id": f"{BASE}/#organization"}}

def generar_llibre(b):
    url = f"{BASE}/llibres/{b['slug']}/"
    au = AUTORS[b["autor"]]
    il = AUTORS.get(b.get("il_lustrador") or "")
    sec = SECCIONS.get(b.get("seccio") or "")
    properament = b.get("estat") == "properament"
    credit = f"{b['titol']}, de {signatura(au)}" + (f" amb il·lustracions de {signatura(il)}" if il else "") + ". "
    desc = b["descripcio"] or resum(credit + b["sinopsi"])
    titol = f"{b['titol']} · {b['genere']} en català | Portantveus"
    if len(titol) > 65:
        titol = f"{b['titol']} | Portantveus"
    dades = []
    if b.get("isbn"): dades.append(("ISBN", isbn_guions(b["isbn"])))
    dades += [("Gènere", e(b["genere"]))]
    if b.get("col_leccio"): dades.append(("Col·lecció", e(b["col_leccio"])))
    if sec: dades.append(("Secció", e(sec["nom"])))
    dades += [("Idioma", "Català"), ("Text" if il else "Autoria", nom_autor(au))]
    if il: dades.append(("Il·lustracions", nom_autor(il)))
    dades.append(("Editorial", "Portantveus"))
    rv = b.get("reserva") or {}
    if properament: dades.append(("Estat", "Reserva oberta" if rv.get("actiu") else "Properament"))
    elif b.get("sense_estoc"): dades.append(("Estat", "Sense estoc · reserva oberta" if rv.get("actiu") else "Sense estoc"))
    if b.get("format"): dades.append(("Format", e(b["format"])))
    if b.get("pagines"): dades.append(("Pàgines", str(b["pagines"])))
    mn, mx = b.get("edat_min"), b.get("edat_max")
    if mn and mx: dades.append(("Edat recomanada", f"De {mn} a {mx} anys"))
    elif mn: dades.append(("Edat recomanada", f"A partir de {mn} anys"))
    if b.get("data_publicacio"): dades.append(("A la venda" if properament else "Publicació", e(data_cat(b["data_publicacio"]))))
    dl = "".join(f"<dt>{k}</dt><dd>{v}</dd>" for k, v in dades)
    if a_la_venda_amb_cistella(b):
        comprar = bloc_compra(b)
    elif rv.get("actiu"):
        comprar = bloc_reserva(b, url)
    elif b.get("on_comprar"):
        botons = "".join(f'<li><a class="btn" href="{e(x["url"])}" rel="noopener">{e(x["nom"])}</a></li>' for x in b["on_comprar"])
        comprar = f'<div class="comprar"><strong>On el pots trobar:</strong><ul>{botons}</ul></div>'
    elif properament or not b.get("isbn"):
        assumpte = "Avisa'm: " + b["titol"]
        comprar = (f'<div class="comprar"><strong>Properament a les llibreries</strong><p>Vols que t\'avisem quan surti? Escriu-nos a '
                   f'<a href="mailto:{ED["email"]}?subject={e(assumpte)}">{ED["email"]}</a>.</p></div>')
    else:
        comprar = (f'<div class="comprar"><strong>On el pots trobar:</strong><p>Demana\'l a la teva llibreria de confiança '
                   f'amb l\'ISBN <strong>{isbn_guions(b["isbn"])}</strong>, o escriu-nos a '
                   f'<a href="mailto:{ED["email"]}?subject={e("Comanda: " + b["titol"])}">{ED["email"]}</a> i te l\'enviem.</p></div>')
    altres = "".join(targeta(x) for x in D["llibres"] if x["slug"] != b["slug"])
    autoria = (f'Text: {nom_autor(au)} · Il·lustracions: {nom_autor(il)}' if il else nom_autor(au))
    if b.get("col_leccio"): autoria += f' · Col·lecció {e(b["col_leccio"])}'
    cos = f"""    <div class="container">
      {molles([("Inici", "/"), ("Catàleg", "/#projectes")] + ([(sec["nom"], f"/#{sec['slug']}")] if sec else []) + [(b["titol"], None)])}
      <article class="fitxa{' amb-video' if b.get('video') else ''}">
        {'<div class="fitxa-esq">' if b.get('video') else ''}<div class="fitxa-img{' paper' if b.get('foto_fons_clar', b.get('seccio') == 'novella') else ''}">
          <img src="/img/llibre-{b['foto']}-1400.webp" srcset="/img/llibre-{b['foto']}-800.webp 800w, /img/llibre-{b['foto']}-1400.webp 1400w" sizes="(max-width: 900px) 100vw, 560px" alt="{e(b['alt'])}" width="1400" height="934" fetchpriority="high" />
        </div>{bloc_video(b) + "</div>" if b.get('video') else ''}
        <div{' class="fitxa-text"' if b.get('video') else ''}>
          <span class="label">{e(b['genere'])}</span>
          <h1 class="titol">{e(b['titol'])}</h1>
          <p class="autoria">{autoria}</p>
          <h2 class="sub">Sinopsi</h2>
          <div class="sinopsi">{paragrafs(b['sinopsi'])}</div>
          <h2 class="sub">Fitxa tècnica</h2>
          <dl class="dades">{dl}</dl>
          {comprar}
        </div>
      </article>
    </div>
    <section class="altres">
      <div class="container">
        <h2>Altres llibres de Portantveus</h2>
        <div class="graella">{altres}</div>
      </div>
    </section>"""
    molla_sec = [(sec["nom"], f"{BASE}/#{sec['slug']}")] if sec else []
    schemas = [llibre_schema(b), breadcrumb([("Inici", f"{BASE}/"), ("Catàleg", f"{BASE}/#projectes")] + molla_sec + [(b["titol"], url)])]
    if b.get("video"): schemas.append(video_schema(b, url))
    out = ARREL / "llibres" / b["slug"] / "index.html"
    escriure(out, pagina(titol, desc, url, f"{BASE}/img/og-{b['foto']}.jpg", b["alt"], cos, schemas, "book"))
    return url

def generar_autor(a):
    url = f"{BASE}/autors/{a['slug']}/"
    propis = [b for b in D["llibres"] if a["slug"] in (b["autor"], b.get("il_lustrador"))]
    equip = a.get("equip", True)
    titol = f"{a['nom']} · {a['rol_schema']} | Portantveus"
    bio_pla = text_pla(a["bio"])
    desc = resum((f"{a['nom']}, {a['carrec'].lower()} a l'editorial Portantveus. " if equip else "") + bio_pla)
    person = {"@context": "https://schema.org", "@type": "Person", "@id": f"{url}#persona",
              "name": a["nom"], "url": url, "jobTitle": a["rol_schema"], "description": bio_pla,
              "knowsLanguage": "ca"}
    if a.get("foto"): person["image"] = f"{BASE}/img/{a['foto']}.webp"
    if equip: person["worksFor"] = {"@id": f"{BASE}/#organization", "@type": "Organization", "name": ED["nom"]}
    if a.get("naixement"): person["birthDate"] = a["naixement"]
    if a.get("lloc_naixement"): person["birthPlace"] = {"@type": "Place", "name": a["lloc_naixement"]}
    if a.get("defuncio"): person["deathDate"] = a["defuncio"]
    if a.get("lloc_defuncio"): person["deathPlace"] = {"@type": "Place", "name": a["lloc_defuncio"]}
    fw, fh = a.get("foto_mida") or (600, 800)
    credit_foto = f'<figcaption class="credit-foto">{e(a["foto_credit"])}</figcaption>' if a.get("foto_credit") else ""
    foto = (f'<figure class="persona-foto"><img src="/img/{a["foto"]}.webp" alt="{e(a["nom"])}" width="{fw}" height="{fh}" fetchpriority="high" />{credit_foto}</figure>'
            if a.get("foto") else f'<div class="persona-inicials" aria-hidden="true">{e(a.get("inicials", ""))}</div>')
    bio_html = "".join(f"<p>{par}</p>" for par in a["bio"].split("\n\n"))
    molla = ("L'equip", "/#equip") if equip else ("Catàleg", "/#projectes")
    if signatura(a) != a["nom"]: person["alternateName"] = signatura(a)
    if a.get("xarxes"): person["sameAs"] = a["xarxes"]
    targetes = "".join(targeta(b) for b in propis)
    cos = f"""    <div class="container">
      {molles([("Inici", "/"), molla, (a["nom"], None)])}
      <article class="persona">
        {foto}
        <div>
          <span class="label">{e(a['carrec'])}</span>
          <h1 class="titol">{e(a['nom'])}</h1>
          <div class="persona-bio">{bio_html}</div>
        </div>
      </article>
    </div>
    <section class="altres">
      <div class="container">
        <h2>Llibres de {e(a['nom'])}</h2>
        <div class="graella">{targetes}</div>
      </div>
    </section>"""
    schemas = [person, breadcrumb([("Inici", f"{BASE}/"), (molla[0], BASE + molla[1]), (a["nom"], url)])]
    out = ARREL / "autors" / a["slug"] / "index.html"
    escriure(out, pagina(titol, desc, url, f"{BASE}/og-image.png", "Portantveus — Editorial en català", cos, schemas, "profile"))
    return url

def targeta_cistella(b):
    """Targeta d'un llibre del catàleg a la pàgina de la cistella: si es pot comprar, botó per afegir-lo;
    si encara no ha sortit, enllaç a la reserva de la seva fitxa."""
    rv = b.get("reserva") or {}
    preu = str(rv.get("preu") or "").strip()
    preu_txt = preu + " €" if preu else ""
    if a_la_venda_amb_cistella(b):
        accio = (f'<button type="button" class="btn btn-linia" data-afegeix="{b["slug"]}">Afegeix a la cistella</button>'
                 '<span class="cat-estat" data-a-cistella hidden>✓ <span>1 exemplar</span> a la cistella</span>')
    elif rv.get("actiu"):
        accio = f'<a class="btn btn-linia" href="/llibres/{b["slug"]}/#reserva">Reserva\'l</a>'
    else:
        accio = f'<a class="btn btn-linia" href="/llibres/{b["slug"]}/">Més informació</a>'
    extra = ""
    if b.get("data_publicacio") and not a_la_venda_amb_cistella(b):
        extra = f' <em>· surt el {e(data_cat(b["data_publicacio"]))}</em>'
    elif b.get("sense_estoc"):
        extra = ' <em>· sense estoc</em>'
    preu_html = f'<span class="cat-preu">{e(preu_txt)}{extra}</span>' if preu_txt else ""
    return (f'<li class="cat-llibre" data-s="{b["slug"]}">'
            f'<a href="/llibres/{b["slug"]}/" tabindex="-1" aria-hidden="true"><img src="/img/llibre-{b["foto"]}-800.webp" alt="" width="800" height="533" loading="lazy" /></a>'
            f'<div class="cat-cos"><small>{e(b["genere"])}</small><a class="t" href="/llibres/{b["slug"]}/">{e(b["titol"])}</a>'
            f'{preu_html}{accio}</div></li>')

def generar_cistella():
    llibres = {b["slug"]: {"t": b["titol"], "p": float(str(b["reserva"]["preu"]).replace(",", ".")),
                           "f": b["foto"], "e": float(str(b["reserva"].get("enviament") or 0).replace(",", "."))}
               for b in D["llibres"] if a_la_venda_amb_cistella(b)}
    endpoint = ED.get("formulari") or f"https://formsubmit.co/{ED['email']}"
    endpoint_ajax = endpoint.replace("formsubmit.co/", "formsubmit.co/ajax/", 1)
    zona = next((b["reserva"].get("enviament_zona") for b in D["llibres"] if a_la_venda_amb_cistella(b)), "") or ""
    cataleg = "".join(targeta_cistella(b) for b in D["llibres"])
    cos = f"""    <div class="container cistella">
      {molles([("Inici", "/"), ("Cistella", None)])}
      <span class="label">Comanda</span>
      <h1>La teva cistella</h1>
      <div class="buida" data-buida hidden><p>La cistella és buida. Tria els llibres que vulguis aquí sota i afegeix-los directament.</p></div>
      <div class="cistella-graella" data-plena hidden>
        <div>
          <ul class="linies" data-linies></ul>
          <div class="totals">
            <span>Llibres</span><span data-subtotal></span>
            <span>Enviament a domicili{" (" + e(zona) + ")" if zona else ""}</span><span data-enviament></span>
            <span class="tot">Total</span><span class="tot" data-total></span>
            <small>Per a enviaments fora de la {e(zona) if zona else "zona habitual"}, escriu-nos a <a href="mailto:{ED['email']}">{ED['email']}</a>.</small>
          </div>
        </div>
        <section class="reserva" aria-labelledby="dades-titol" style="margin-top:0">
          <span class="label">Dades d'enviament</span>
          <h2 id="dades-titol">Finalitza la comanda</h2>
          <p class="nota">No has de pagar res ara: et respondrem per correu per confirmar la comanda i explicar-te com fer el pagament.</p>
          <form class="form" action="{e(endpoint)}" method="POST" data-ajax="{e(endpoint_ajax)}" novalidate>
            <input type="hidden" name="_template" value="table" />
            <input type="hidden" name="_captcha" value="false" />
            <input type="text" name="_honey" class="mel" tabindex="-1" autocomplete="off" aria-hidden="true" />
            <div class="ple"><label for="f-nom">Nom i cognoms *</label><input id="f-nom" type="text" name="Nom" autocomplete="name" required /></div>
            <div><label for="f-email">Correu electrònic *</label><input id="f-email" type="email" name="email" autocomplete="email" required /></div>
            <div><label for="f-tel">Telèfon *</label><input id="f-tel" type="tel" name="Telèfon" autocomplete="tel" required aria-describedby="f-tel-ajuda" /><small class="ajuda" id="f-tel-ajuda">El necessitem perquè l'empresa de missatgeria pugui contactar amb tu per fer l'entrega.</small></div>
            {camps_adreca()}
            <div class="ple"><label for="f-msg">Comentaris</label><textarea id="f-msg" name="Comentaris" placeholder="Si és per regalar, si vols una dedicatòria… explica'ns el que vulguis."></textarea></div>
            <label class="consent ple"><input type="checkbox" name="Consentiment" value="Sí" required /> <span>Accepto que l'editorial Portantveus faci servir aquestes dades només per gestionar aquesta comanda i posar-se en contacte amb mi. No les cedirem a ningú. Pots demanar que les esborrem escrivint a <a href="mailto:{ED['email']}">{ED['email']}</a>.</span></label>
            <button class="btn" type="submit">Envia la comanda</button>
            <p class="form-estat" role="status" aria-live="polite"></p>
          </form>
        </section>
      </div>
      <div class="gracies buida" data-gracies hidden><strong>Gràcies! Hem rebut la teva comanda.</strong><p>Aviat et respondrem a <span data-correu>el teu correu</span> per confirmar-la i explicar-te com fer el pagament.</p><a class="btn" href="/">Tornar a l'inici</a></div>
      <section class="mes-llibres" data-cataleg aria-labelledby="cat-titol">
        <span class="label">Catàleg de Portantveus</span>
        <h2 id="cat-titol" data-cat-titol>Vols afegir-hi algun altre llibre?</h2>
        <ul class="cat-graella">{cataleg}</ul>
      </section>
      <noscript><p class="nota">La cistella necessita JavaScript. Pots fer la comanda escrivint a <a href="mailto:{ED['email']}">{ED['email']}</a>.</p></noscript>
    </div>
    <script>
document.addEventListener("DOMContentLoaded",function(){{
  var L={json.dumps(llibres, ensure_ascii=False)};
  var eur=function(n){{return n.toFixed(2).replace(".",",").replace(",00","")+" €"}};
  var $=function(s){{return document.querySelector(s)}};
  var f=$("form.form"),estat=$(".form-estat");
  function linies(){{return Cistella.llegir().filter(function(x){{return L[x.s]}})}}
  function calcula(){{var c=linies(),sub=0,env=0;c.forEach(function(x){{sub+=L[x.s].p*x.q;env=Math.max(env,L[x.s].e)}});return {{c:c,sub:sub,env:env,tot:sub+env}}}}
  function pinta(){{
    if(!$("[data-gracies]").hidden)return;
    var r=calcula();$("[data-buida]").hidden=!!r.c.length;$("[data-plena]").hidden=!r.c.length;
    $("[data-linies]").innerHTML=r.c.map(function(x){{var l=L[x.s];return '<li class="linia" data-s="'+x.s+'"><a href="../llibres/'+x.s+'/"><img src="../img/llibre-'+l.f+'-800.webp" alt="" width="96" height="64" /></a><div><a class="t" href="../llibres/'+x.s+'/">'+l.t.replace(/</g,"&lt;")+'</a><span class="pu">'+eur(l.p)+' / exemplar</span><br><span class="quant"><button type="button" data-d="-1" aria-label="Un exemplar menys">−</button><span>'+x.q+'</span><button type="button" data-d="1" aria-label="Un exemplar més">+</button></span></div><div class="sub">'+eur(l.p*x.q)+'<button type="button" class="treu">Treu</button></div></li>'}}).join("");
    var q={{}};r.c.forEach(function(x){{q[x.s]=x.q}});
    document.querySelectorAll(".cat-llibre[data-s]").forEach(function(li){{var n=q[li.dataset.s]||0,st=li.querySelector("[data-a-cistella]"),b=li.querySelector("[data-afegeix]");if(!st||!b)return;li.classList.toggle("dins",!!n);st.hidden=!n;st.querySelector("span").textContent=n===1?"1 exemplar":n+" exemplars";b.textContent=n?"Afegeix-ne un altre":"Afegeix a la cistella"}});
    $("[data-cat-titol]").textContent=r.c.length?"Vols afegir-hi algun altre llibre?":"Tria els teus llibres";
    $("[data-subtotal]").textContent=eur(r.sub);$("[data-enviament]").textContent=eur(r.env);$("[data-total]").textContent=eur(r.tot);
  }}
  $("[data-linies]").addEventListener("click",function(ev){{
    var li=ev.target.closest(".linia");if(!li)return;var c=Cistella.llegir(),x=c.filter(function(i){{return i.s===li.dataset.s}})[0];if(!x)return;
    if(ev.target.classList.contains("treu"))x.q=0;else if(ev.target.dataset.d)x.q=Math.min(50,x.q+parseInt(ev.target.dataset.d,10));else return;
    Cistella.desar(c);
  }});
  $("[data-cataleg]").addEventListener("click",function(ev){{var b=ev.target.closest("[data-afegeix]");if(b)Cistella.afegir(b.dataset.afegeix,1)}});
  document.addEventListener("cistella",pinta);window.addEventListener("storage",pinta);pinta();
  f.addEventListener("submit",function(ev){{
    ev.preventDefault();
    if(!f.checkValidity()){{f.reportValidity();return;}}
    if(f._honey.value)return;
    var r=calcula();if(!r.c.length)return;
    var btn=f.querySelector("button[type=submit]");btn.disabled=true;estat.className="form-estat";estat.textContent="Enviant…";
    var dades={{}};new FormData(f).forEach(function(v,k){{dades[k]=v}});
    var n=r.c.reduce(function(s,x){{return s+x.q}},0);
    dades._subject="Nova comanda: "+n+(n===1?" llibre":" llibres")+" ("+eur(r.tot)+")";
    dades.Comanda=r.c.map(function(x){{return x.q+" × "+L[x.s].t+" ("+eur(L[x.s].p)+") = "+eur(L[x.s].p*x.q)}}).join(" | ");
    dades.Llibres=eur(r.sub);dades.Enviament=eur(r.env);dades.Total=eur(r.tot);
    fetch(f.dataset.ajax,{{method:"POST",headers:{{"Content-Type":"application/json","Accept":"application/json"}},body:JSON.stringify(dades)}})
      .then(function(x){{return x.json().then(function(j){{if(!x.ok||j.success===false||j.success==="false")throw j;}})}})
      .then(function(){{Cistella.buidar();$("[data-plena]").hidden=true;$("[data-buida]").hidden=true;$("[data-cataleg]").hidden=true;var g=$("[data-gracies]");g.querySelector("[data-correu]").textContent=dades.email;g.hidden=false;window.scrollTo(0,0);}})
      .catch(function(){{btn.disabled=false;estat.className="form-estat error";estat.innerHTML='No s\\'ha pogut enviar. Torna-ho a provar o escriu-nos a <a href="mailto:{ED['email']}">{ED['email']}</a>.';}});
  }});
}});
</script>"""
    url = f"{BASE}/cistella/"
    escriure(ARREL / "cistella" / "index.html",
             pagina("Cistella | Portantveus", "La teva cistella de llibres de l'editorial Portantveus.", url,
                    f"{BASE}/og-image.png", "Portantveus — Editorial en català", cos, [], prefix="../", robots="noindex, follow"))

def sincronitzar_sinopsis(src):
    """Posa a cada targeta del catàleg de la portada la sinopsi de llibres.json
    (els <p class="sinopsis-text"> de l'<article> que enllaça a llibres/<slug>/)."""
    for b in D["llibres"]:
        m = re.search(r'href="llibres/' + re.escape(b["slug"]) + r'/', src)
        if not m:
            continue
        ini = src.rfind("<article", 0, m.start()); fi = src.find("</article>", m.start())
        art = src[ini:fi]
        ps = list(re.finditer(r'[ \t]*<p class="sinopsis-text">.*?</p>\n?', art, re.S))
        if not ps:
            continue
        sagnat = re.match(r"[ \t]*", ps[0].group(0)).group(0)
        nous = "".join(f'{sagnat}<p class="sinopsis-text">{par.strip()}</p>\n'
                       for par in b["sinopsi"].split("\n\n") if par.strip())
        art = art[:ps[0].start()] + nous + art[ps[-1].end():]
        src = src[:ini] + art + src[fi:]
    return src

def actualitzar_index():
    p = ARREL / "index.html"
    src = p.read_text(encoding="utf-8")
    bloc = ("<!-- GEN:jsonld (generat per tools/generar.py, no editar a mà) -->\n  "
            + jsonld(org_schema()) + "\n  " + jsonld(cataleg_schema()) + "\n  <!-- /GEN:jsonld -->")
    nou, n = re.subn(r"<!-- GEN:jsonld.*?<!-- /GEN:jsonld -->", lambda m: bloc, src, flags=re.S)
    if n != 1:
        raise SystemExit("No s'han trobat els marcadors GEN:jsonld a index.html")
    nou = sincronitzar_sinopsis(nou)
    if "nav-cistella" not in nou:
        nou = nou.replace('<li><a href="#contacte">Contacte</a></li>\n    </ul>',
                          '<li><a href="#contacte">Contacte</a></li>\n      ' + enllac_cistella("cistella/") + '\n    </ul>', 1)
        nou = nou.replace("</style>", """    .nav-cistella { position: relative; display: inline-flex; align-items: center; }
    .nav-cistella svg { width: 22px; height: 22px; display: block; }
    .nav-cistella [data-cistella-n] { position: absolute; top: -8px; right: -10px; min-width: 18px; height: 18px; padding: 0 5px; border-radius: 9px; background: var(--rust); color: #fff; font-family: 'Poppins', sans-serif; font-weight: 700; font-size: .62rem; letter-spacing: 0; line-height: 18px; text-align: center; }
    [data-cistella-n][hidden] { display: none; }
  </style>""", 1)
        nou = nou.replace("</body>", '  <script src="cistella.js" defer></script>\n</body>', 1)
    escriure(p, nou)
    p404 = ARREL / "404.html"
    escriure(p404, p404.read_text(encoding="utf-8"))

def sitemap(urls):
    files = [(f"{BASE}/", "1.0")] + [(u, "0.8") for u in urls["llibres"]] + [(u, "0.6") for u in urls["autors"]]
    body = "\n".join(f"  <url>\n    <loc>{u}</loc>\n    <lastmod>{AVUI}</lastmod>\n    <priority>{p}</priority>\n  </url>" for u, p in files)
    (ARREL / "sitemap.xml").write_text(
        f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{body}\n</urlset>\n',
        encoding="utf-8")

if __name__ == "__main__":
    urls = {"llibres": [generar_llibre(b) for b in D["llibres"]],
            "autors": [generar_autor(a) for a in D["autors"] if te_pagina(a)]}
    generar_cistella()
    actualitzar_index()
    sitemap(urls)
    print(f"Generades {len(urls['llibres'])} pàgines de llibre, {len(urls['autors'])} d'autor, sitemap i JSON-LD d'index.html")
