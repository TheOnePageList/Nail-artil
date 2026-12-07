import json, re, os, html, urllib.parse, sys, math
BASE=os.path.dirname(os.path.abspath(__file__))
# Friendly checks: if a folder is missing, say so in plain words instead of a traceback
_missing=[]
for _need in ["config.json", os.path.join("components","theme.css"), os.path.join("js","theme.js")]:
    if not os.path.exists(os.path.join(BASE,_need)): _missing.append(_need)
if _missing:
    print("")
    print("  BUILD STOPPED — a folder/file is missing next to build.py:")
    for _m in _missing: print("    MISSING: " + _m)
    print("")
    print("  build.py must sit in the SAME folder as:")
    print("    config.json")
    print("    components/  (with theme.css, header.html, hero.html, ...)")
    print("    js/          (theme.js, slider.js, filter.js, popup.js)")
    print("")
    print("  You are running it from: " + BASE)
    print("  Fix: move build.py + build.bat + config.json + components/ + js/")
    print("       into ONE folder together (for example: ...\\New With Temp\\site\\)")
    print("       then double-click build.bat inside that folder.")
    print("")
    sys.exit(1)
cfg=json.load(open(os.environ.get("ZEE_CONFIG", os.path.join(BASE,"config.json")), encoding="utf-8"))
# Studio-proofing: the Studio and a human write the SAME config in different shapes.
# Normalise EVERYTHING here, once, so nothing below ever crashes on a shape:
#   categories: ["Hair"]  OR  [{"key":"hair","label":"Hair"}]  OR  [{"label":"Hair"}]
#   services:   [{"title":...}]  OR  ["Glam Nails"]  OR  services missing image/options/...
#   hero slides: [{"image":...}]  OR  ["image1.jpg"]   hero taglines: "one line" OR ["..."]
def _slug(s):
    s=re.sub(r"[^a-z0-9]+","-",str(s or "").strip().lower()).strip("-")
    return s or "category"
# categories -> always [{"key","label"}]
_norm_cats=[]
for _c in cfg.get("categories", []) or []:
    if isinstance(_c, str):
        _norm_cats.append({"key":_slug(_c),"label":_c})
    elif isinstance(_c, dict):
        _lab=_c.get("label") or _c.get("key") or ""
        _norm_cats.append({"key":_c.get("key") or _slug(_lab),"label":_lab or _c.get("key",""),"color":_c.get("color","")})
    else:
        _norm_cats.append({"key":_slug(_c),"label":str(_c)})
cfg["categories"]=_norm_cats
_cat_by_label={c["label"].lower():c["key"] for c in _norm_cats}
# services -> always dicts, with defaults, and category names ("Hair") mapped to keys ("hair")
_norm_svcs=[]
for _s in cfg.get("services", []) or []:
    if isinstance(_s, str): _s={"title":_s}
    if not isinstance(_s, dict): _s={"title":str(_s)}
    _s.setdefault("image","image1.jpg"); _s.setdefault("title","Service")
    _s.setdefault("category",""); _s.setdefault("price",""); _s.setdefault("duration","")
    _s.setdefault("desc",""); _s.setdefault("options",[]); _s.setdefault("includes",[])
    _s.setdefault("wa",""); _s.setdefault("priceType","fixed")
    if not isinstance(_s.get("options"), list): _s["options"]=[str(_s["options"])]
    if not isinstance(_s.get("includes"), list): _s["includes"]=[str(_s["includes"])]
    if _s["category"] and _s["category"].lower() in _cat_by_label:
        _s["category"]=_cat_by_label[_s["category"].lower()]
    _norm_svcs.append(_s)
cfg["services"]=_norm_svcs
# --- PRICED OPTIONS + ADD-ONS -------------------------------------------------
# Studio shapes (all accepted, all old configs keep working):
#   options: ["Short", "Long"]                                   (legacy, price 0)
#   options: [{"label":"Short","price":400},                      (full price)
#             {"label":"Long","price":500},
#             {"label":"3D Art","priceDelta":150}]                (base + 150)
#   addons:  [{"label":"Live video consultation","price":150},
#             {"label":"Extra class — 1-on-1 tutorial","price":250,"desc":"45 min, after your appointment"}]
#   Top-level "addons" / "addOns" = catalogue shown on EVERY service that does
#   not define its own addons. A service can also list catalogue ids:
#   addons: ["video-call", "extra-class"]  (looked up in the top-level catalogue)
# A label with no price at all means "no price change" — never a crash.
def _num(v):
    if v is None or v=="": return None
    if isinstance(v,(int,float)): return float(v)
    s=re.sub(r"[^0-9.\-]","",str(v))
    try: return float(s) if s not in ("","-",".") else None
    except ValueError: return None
def _norm_price_item(it):
    if isinstance(it, str): return {"label":it,"price":None,"priceDelta":None,"desc":"","duration":""}
    if not isinstance(it, dict): return {"label":str(it),"price":None,"priceDelta":None,"desc":"","duration":""}
    lab=it.get("label") or it.get("name") or it.get("title") or ""
    return {"label":str(lab),"price":_num(it.get("price", it.get("total", it.get("amount")))),
            "priceDelta":_num(it.get("priceDelta", it.get("delta", it.get("extra", it.get("add"))))),
            "desc":str(it.get("desc") or it.get("description") or ""),"duration":str(it.get("duration") or ""),
            "id":str(it.get("id") or it.get("key") or "") or None}
def _norm_addons(raw, catalogue):
    out=[]
    for it in raw or []:
        if isinstance(it, str):
            hit=[c for c in catalogue if (c.get("id") or c.get("label","").lower())==it.strip().lower() or c.get("label","")==it]
            if hit: out.append(hit[0])
            else: out.append({"label":it,"price":None,"priceDelta":None,"desc":"","duration":"","id":None})
        else: out.append(_norm_price_item(it))
    return out
_global_addons=[_norm_price_item(a) for a in (cfg.get("addons") or cfg.get("addOns") or cfg.get("extras") or [])]
# --- BANKING DETAILS (Studio) -------------------------------------------------
# One switch controls it everywhere: "enabled": false = banking details appear
# NOWHERE (not on the card, not in the PDF). Flip it on and fill the five fields
# and the PayShap promo + details show on the card and in the quote PDF.
_bk=cfg.get("banking") or cfg.get("bankDetails") or {}
_banking_cfg={"enabled": bool(_bk.get("enabled")),
  "bankName": str(_bk.get("bankName") or _bk.get("bank") or "").strip(),
  "accountName": str(_bk.get("accountName") or _bk.get("accountHolder") or "").strip(),
  "payshapNumber": str(_bk.get("payshapNumber") or _bk.get("payshap") or "").strip(),
  "accountNumber": str(_bk.get("accountNumber") or "").strip(),
  "branchCode": str(_bk.get("branchCode") or "").strip(),
  "promo": str(_bk.get("promo") or _bk.get("payshapPromo") or "Pay in seconds with PayShap — no waiting, no delays. Your booking is secured the moment your payment lands.").strip()}
for _s in cfg["services"]:
    _s["_optionsPriced"]=[_norm_price_item(o) for o in (_s.get("options") or [])]
    _s["_addons"]=_norm_addons(_s.get("addons") or _s.get("addOns") or _s.get("extras"), _global_addons) if (_s.get("addons") or _s.get("addOns") or _s.get("extras")) else list(_global_addons)
    _s["_basePriceNum"]=None if _s.get("priceType")=="poa" else _num(_s.get("price",""))
    # Disclaimer / "need to know": per-service "disclaimer" (string or list of lines),
    # else "needToKnow", else the top-level fallback. Empty = section hides itself.
    _d=_s.get("disclaimer") or _s.get("needToKnow") or _s.get("need_to_know") or cfg.get("disclaimer") or ""
    _s["_disclaimer"]=" ".join([str(x).strip() for x in _d if str(x).strip()]) if isinstance(_d, list) else str(_d).strip()

# hero -> slides always dicts, taglines always a list
_hero=cfg.get("hero") or {}
if not isinstance(_hero, dict): _hero={}; cfg["hero"]=_hero
_norm_slides=[]
for _h in _hero.get("slides", []) or []:
    if isinstance(_h, str): _norm_slides.append({"image":_h,"alt":""})
    elif isinstance(_h, dict):
        _h.setdefault("image","image1.jpg"); _h.setdefault("alt",""); _norm_slides.append(_h)
    else: _norm_slides.append({"image":"image1.jpg","alt":""})
if not _norm_slides: _norm_slides=[{"image":"image1.jpg","alt":""}]
_hero["slides"]=_norm_slides
if isinstance(_hero.get("taglines"), str): _hero["taglines"]=[_hero["taglines"]]
_hero.setdefault("taglines",[cfg.get("brand",{}).get("tagline","") if isinstance(cfg.get("brand"),dict) else ""])
# top-level blocks that must be dicts
for _k in ("brand","meta","theme","links","contact","sections","pricing","booking","design","labels","layout"):
    if not isinstance(cfg.get(_k), dict): cfg[_k]={}
# --- TEMPLATE v2 (C): design / labels / layout / booking with safe defaults ---
# Old configs without these blocks still build exactly like before.
# --- FONT LIBRARY ---------------------------------------------------------
# Central catalogue shared with Studio; custom families remain supported.
with open(os.path.join(BASE,"font-catalog.json"),encoding="utf-8") as _catalog_file:
    FONT_CATALOG=json.load(_catalog_file)
FONT_LIBRARY=FONT_CATALOG["weights"]
SCRIPT_FONTS=set(FONT_CATALOG["groups"]["Signature & calligraphy"]+FONT_CATALOG["groups"]["Handwritten & freehand"])
FONT_ALIASES={"Playfair":"Playfair Display","Cormorant":"Cormorant Garamond"}
def _font(name, default):
    raw=str(name or "").strip()
    fam=FONT_ALIASES.get(raw,raw) or default
    # Never interpolate arbitrary markup/CSS into font tokens.
    if not re.fullmatch(r"[\w -]{1,80}",fam): fam=default
    return fam,FONT_LIBRARY.get(fam,"400")

_DESIGN={"corner":"sharp","cornerRadius":"0px","headingFont":"Marcellus","bodyFont":"Jost","brandFont":"","heroFont":"","brandCase":"upper",
 "colors":{"dark":{"bg":"#000000","fg":"#E7E9EA","muted":"#9BA0A5","line":"#4A5058","hover":"#16181C","chip":"#16181C","accent":"#B9A27A"},
 "light":{"bg":"#FFFFFF","fg":"#0F1419","muted":"#4A5A64","line":"#D5DCE2","hover":"#EFF3F4","chip":"#F7F9F9","accent":"#7A6238"}},
 "heroMode":"slideshow","heroHeight":"clamp(220px, 32vw, 280px)","sliderIntervalMs":4500,"lineStyle":"solid","lineWidth":"1px"}
def _merge(d, default):
    out=dict(default)
    for k,v in (d or {}).items():
        out[k]=_merge(v, default[k]) if isinstance(v,dict) and isinstance(default.get(k),dict) else v
    return out
design=_merge(cfg.get("design"), _DESIGN)
if design["corner"]=="soft": design["cornerRadius"]="10px"
elif design["corner"]=="round": design["cornerRadius"]="24px"
elif design["corner"]=="sharp": design["cornerRadius"]="0px"
# Resolve all four roles. Only selected, distinct font families are requested.
for _role,_default in (("heading","Marcellus"),("body","Jost"),("brand",None),("hero",None)):
    _fallback=_default or design["headingFont"]
    design[_role+"Font"],design["_"+_role+"Weights"]=_font(design.get(_role+"Font"),_fallback)
_font_families={design[r+"Font"]:design["_"+r+"Weights"] for r in ("heading","body","brand","hero")}
_font_links="\n  ".join('<link rel="stylesheet" href="%s">'%html.escape("https://fonts.googleapis.com/css2?family="+urllib.parse.quote_plus(fam)+":wght@"+weights+"&display=swap",quote=True) for fam,weights in _font_families.items())
design["brandTracking"]="0em" if design["brandFont"] in SCRIPT_FONTS else ".12em"
design["brandLeading"]="1.45" if design["brandFont"] in SCRIPT_FONTS else "1.2"
design["heroLeading"]="1.5" if design["heroFont"] in SCRIPT_FONTS else "1.35"
design["brandWordmark"]=cfg["brand"].get("name","") if design.get("brandCase")=="name" else cfg["brand"].get("nameUpper","")
# --- FONT SIZES -----------------------------------------------------------
# fontSizes = per-section sizes. textSizes = per-textbox overrides that fold
# into their section size (brand.name -> brand, brand.tagline -> hero, ...).
# Per-service keys (services.N.title / .desc / .disclaimer) are handled in the
# strip loop below: data-fs-* for the pop-up, inline vars for the card.
_FONTSIZES={"brand":20,"hero":28,"sectionTitle":22,"cardTitle":16,"cardText":13,"cardMeta":12,"popupTitle":24,"popupText":14,"button":14,"smallPrint":11,"body":14}
def valid_size(v, default):
    try: return max(9, min(64, float(v))) if math.isfinite(float(v)) else default
    except (TypeError, ValueError): return default
fontSizes={k:valid_size((cfg.get("fontSizes") or {}).get(k,v),v) for k,v in _FONTSIZES.items()}
textSizes=cfg.get("textSizes") or {}
for _k,_v in list(textSizes.items()):
    try: _v=valid_size(_v, 14)
    except (TypeError, ValueError): continue
    if _k=="brand.name": fontSizes["brand"]=_v
    elif _k=="brand.tagline" or _k.startswith("hero.taglines"): fontSizes["hero"]=_v
    elif _k in ("sections.servicesTitle","contact.heading"): fontSizes["sectionTitle"]=_v
    elif _k=="contact.text": fontSizes["body"]=_v
    elif _k=="disclaimer": fontSizes["smallPrint"]=_v
labels=dict({"servicesWord":"Services","servicesWordLower":"services","navAbout":"About","navServices":"Services","navContact":"Contact","bookButton":"Book on WhatsApp","tapToView":"Tap to view","whatsIncluded":"What's included","durationLabel":"Duration:","fromLabel":"From","searchPlaceholder":"Search services…","showing":"Showing","ofWord":"of","forWord":"for","noMatches":"No matches for","tryAnother":"try another word, or tap All.","noServicesInCategory":"No services in this category yet — try All.","tapStripHint":"Tap a strip to open its details & book.","allLabel":"All"}, **(cfg.get("labels") or {}))
layout=dict({"maxWidth":"760px","rails":True,"stripStyle":"list","popupMaxWidth":"560px","popupAspect":"16/9"}, **(cfg.get("layout") or {}))
layout["maxWidth"] = layout["maxWidth"] if re.fullmatch(r"[0-9]{3,4}px",str(layout["maxWidth"])) else "760px"
layout["popupMaxWidth"] = layout["popupMaxWidth"] if re.fullmatch(r"[0-9]{3,4}px",str(layout["popupMaxWidth"])) else "560px"
sections=dict({"showHero":True,"showLinks":True,"showServices":True,"showContact":True,"servicesTitle":"Price List"}, **(cfg.get("sections") or {}))
booking=dict({"channel":"whatsapp","phone":"","email":"","formUrl":"","depositAmount":"","depositNote":""}, **(cfg.get("booking") or {}))
def booking_href(msg=""):
    ch=booking.get("channel","whatsapp")
    if ch=="phone": return "tel:"+booking.get("phone","")
    if ch=="email": return "mailto:"+booking.get("email","")+"?subject="+urllib.parse.quote(msg)
    if ch=="form": return booking.get("formUrl") or "#contact"
    return "https://wa.me/%s?text=%s"%(cfg["links"]["whatsappNumber"], urllib.parse.quote(msg or cfg["links"]["whatsappGreeting"]))
# --- CONTACT LINKS: pick which links show + icons / words / both ---
# Config shape (in config.json, top level):
#   "contactLinks": {"style": "words", "links": [
#       {"id": "whatsapp", "enabled": true},
#       {"id": "instagram", "label": "IG", "url": "https://...", "enabled": true},
#       {"id": "tiktok", "enabled": false}
#   ]}
#   style: "icons" = icon only | "words" = full words only (V1 look) | "both" = icon + word
#   Each link: id picks a preset (label + icon + where its URL comes from).
#   Override any preset with "label" / "url" / "icon". Omit "links" = all presets, in preset order.
#   Old configs without contactLinks still work: they fall back to links.quickLinks,
#   then to Instagram + Facebook + Book (the old hard-coded 3).
# Shared offline SVG library, also used by Studio's icon picker.
with open(os.path.join(BASE,"icon-catalog.json"),encoding="utf-8") as _icon_file:
    _ICON_CATALOG=json.load(_icon_file)
_CONTACT_ICONS={k:v["svg"] for k,v in _ICON_CATALOG.items()}
# (id, default label, default icon key) — order here = order on the page when links are omitted.
_CONTACT_PRESETS=[("whatsapp","WhatsApp","whatsapp"),("instagram","Instagram","instagram"),("facebook","Facebook","facebook"),("tiktok","TikTok","tiktok"),("phone","Call","phone"),("email","Email","email"),("pricelist","Price List","list"),("gallery","Gallery","images"),("location","Location","location"),("website","Website","website")]
def gallery_images():
    result=[]; seen=set()
    for item in cfg["hero"].get("slides",[])+cfg.get("services",[]):
        image=item.get("image", "")
        if image and image not in seen:
            seen.add(image); result.append((image,item.get("alt") or item.get("title") or "Salon inspiration"))
    return result

def _contact_url(preset_id):
    L=cfg.get("links",{}) or {}; C=cfg.get("contact",{}) or {}; B=booking
    if preset_id=="whatsapp": return ("https://wa.me/%s?text=%s"%(L["whatsappNumber"],urllib.parse.quote(C.get("whatsappGreeting") or L.get("whatsappGreeting","")))) if L.get("whatsappNumber") else ""
    if preset_id=="instagram": return L.get("instagram","") or ""
    if preset_id=="facebook": return L.get("facebook","") or ""
    if preset_id=="tiktok": return L.get("tiktok","") or C.get("tiktok","") or ""
    if preset_id=="phone":
        ph=B.get("phone","") or C.get("phone","") or ""
        return ("tel:"+ph) if ph else ""
    if preset_id=="email":
        em=B.get("email","") or C.get("email","") or ""
        return ("mailto:"+em) if em else ""
    if preset_id=="pricelist": return L.get("priceList","") or ("#cards" if sections["showServices"] else "")
    if preset_id=="gallery": return L.get("gallery","") or ("#gallery" if gallery_images() else "")
    if preset_id=="location":
        if L.get("location"): return L["location"]
        addr=C.get("address","") or ""
        return ("https://www.google.com/maps/search/?api=1&query="+urllib.parse.quote(addr)) if addr else ""
    if preset_id=="website": return L.get("website","") or ""
    return ""
def _normalise_contact_links():
    raw=cfg.get("contactLinks") or (cfg.get("contact") or {}).get("contactLinks") or (cfg.get("links") or {}).get("contactLinks")
    # --- Style toggle: accept "icons"/"icon", "words"/"word"/"labels", "both" ---
    style="words"
    chosen=None
    if isinstance(raw, dict):
        style=str(raw.get("style") or raw.get("display") or "words").strip().lower()
        chosen=raw.get("links")
    elif isinstance(raw, str):
        style=raw.strip().lower()
    style={"icon":"icons","icons":"icons","word":"words","words":"words","label":"words","labels":"words","text":"words","both":"both","icon+word":"both","icon+text":"both"}.get(style,"words")
    # --- Which links: explicit list, else legacy quickLinks, else all presets ---
    picked=[]
    if isinstance(chosen, list):
        for item in chosen:
            if isinstance(item, str):
                picked.append({"id":item.strip().lower(),"enabled":True})
            elif isinstance(item, dict):
                d=dict(item); d["id"]=str(d.get("id") or d.get("key") or "").strip().lower()
                if d["id"]: picked.append(d)
    elif isinstance(cfg.get("links",{}).get("quickLinks"), list) and cfg["links"]["quickLinks"]:
        for l in cfg["links"]["quickLinks"]:
            if isinstance(l, dict):
                picked.append({"id":str(l.get("icon") or l.get("id") or l.get("label") or "").strip().lower(),"label":l.get("label",""),"url":l.get("url",""),"icon":l.get("icon",""),"enabled":l.get("enabled",True)})
    else:
        picked=[{"id":pid,"enabled":True} for pid,_,_ in _CONTACT_PRESETS]
    preset_by_id={pid:(lab,ico) for pid,lab,ico in _CONTACT_PRESETS}
    out=[]
    for item in picked:
        pid=item.get("id","")
        if item.get("enabled") is False: continue
        label=item.get("label") or preset_by_id.get(pid,("",""))[0] or pid.title()
        icon_key=item.get("icon") or preset_by_id.get(pid,("",""))[1] or "link"
        if icon_key not in _CONTACT_ICONS: icon_key="link"
        url=str(item.get("url") or "").strip() or _contact_url(pid)
        if url=="__BOOK__": url=booking_href()
        if not url or url=="#" or not re.match(r"^(https?://|mailto:|tel:|#[-\w]+$)",str(url),re.I): continue
        out.append({"id":pid,"label":label,"url":url,"icon":_CONTACT_ICONS[icon_key],"iconKey":icon_key,"color":item.get("color","")})
    return style, out
def link_strip_html():
    style, links=_normalise_contact_links()
    raw=cfg.get("contactLinks") or {}
    color_mode=raw.get("colorMode","mono") if isinstance(raw,dict) else "mono"
    if color_mode not in ("accent","mono","original","custom"): color_mode="mono"
    cells=[]
    for l in links:
        icon=l["icon"]
        label='<span class="contact-link-label">%s</span>'%esc(l["label"])
        inner=icon if style=="icons" else label if style=="words" else icon+label
        target='' if l["url"].startswith('#') else ' target="_blank" rel="noopener noreferrer"' if l["url"].startswith(('http://','https://')) else ''
        color=str(l.get("color") or "")
        custom=(' style="--link-custom:%s"'%color) if re.fullmatch(r'#[0-9a-fA-F]{6}',color) else ''
        cells.append('<a href="%s"%s class="contact-link is-%s" data-icon="%s" aria-label="%s" title="%s"%s>%s</a>'%(esc(l["url"]),target,'icon-only' if style=='icons' else style,esc(l["iconKey"]),esc(l["label"]),esc(l["label"]),custom,inner))
    return "".join(cells), style, color_mode

def esc(s): return html.escape(str(s),quote=True)
def format_price(raw, price_type="fixed"):
    # The currency symbol is added HERE, once, from config — never typed into a price field.
    sym=cfg.get("pricing",{}).get("currencySymbol","R") or "R"
    v=str(raw or "").strip()
    v=re.sub(r"^[R$€£\s]+","",v)  # strip any symbol a human typed in anyway
    if price_type=="poa" or v=="" or v in ("—","-","POA","TBC"): return "Price on request"
    if price_type=="from": return "From %s%s"%(sym, v)
    return "%s%s"%(sym, v)
def render_file(name,ctx=None): return render(open(os.path.join(BASE,"components",name), encoding="utf-8").read(),ctx)
def render(txt,ctx=None):
    def rp(m):
        n=m.group(1).strip()
        if n=="link-strip":
            _cells,_style,_color=link_strip_html()
            if not _cells: return ""
            return render_file("link-strip.html",{"linkStrip":_cells,"contactLinksStyle":_style,"contactLinksColor":_color})
        if n=="book-button-contact": return render_file("book-button.html",{"bookId":"","bookHref":booking_href(cfg["links"]["whatsappGreeting"]),"bookClass":"mt-5 inline-flex items-center justify-center gap-2 bg-[var(--cat)] px-5 py-3 text-sm font-semibold text-[var(--bg)] transition-opacity hover:opacity-90"})
        if n=="book-button-popup": return render_file("book-button.html",{"bookId":'id="popup-book"',"bookHref":booking_href(),"bookClass":"mt-5 flex items-center justify-center gap-2 bg-[var(--cat)] px-4 py-3 text-sm font-semibold text-[var(--bg)] transition-opacity hover:opacity-90"})
        return render_file(n+".html",ctx)
    txt=re.sub(r"\{\{>\s*([\w\-]+)\s*\}\}",rp,txt)
    if "{{heroSlides}}" in txt: txt=txt.replace("{{heroSlides}}","".join('<div class="cover-slide absolute inset-0 opacity-%s transition-opacity duration-[800ms] ease-in-out will-change-[opacity]" style="background: url(\'%s\') center/cover no-repeat;" role="img" aria-label="%s"></div>'%("100" if i==0 else "0",esc(s.get("image","image1.jpg")),esc(s.get("alt",""))) for i,s in enumerate(cfg["hero"].get("slides",[]) if design.get("heroMode")!="single" else cfg["hero"]["slides"][:1])))
    if "{{heroDots}}" in txt: txt=txt.replace("{{heroDots}}","".join('<button class="cover-dot h-[2px] %s transition-all duration-500" aria-label="Slide %d"%s></button>'%("w-6 bg-white" if i==0 else "w-3 bg-white/40 hover:bg-white/70",i+1,' aria-current="true"' if i==0 else "") for i in range(len(cfg["hero"].get("slides",[])) if design.get("heroMode")!="single" else 1)))
    if "{{filterPills}}" in txt:
        pills=['<button type="button" data-filter="all" aria-pressed="true" class="filter-btn is-active-filter flex cursor-pointer items-center justify-center gap-1.5 px-2.5 py-1 text-center text-[11px] font-medium transition-all duration-200 bg-[var(--fg)] font-semibold text-[var(--bg)] shadow-sm"><span>%s</span></button>'%esc(labels["allLabel"])]
        for c in cfg["categories"]: pills.append('<button type="button" data-filter="%s" aria-pressed="false" class="filter-btn flex cursor-pointer items-center justify-center gap-1.5 px-2.5 py-1 text-center text-[11px] font-medium transition-all duration-200 text-[var(--muted)] hover:text-[var(--fg)]"><span style="display:inline-block;width:8px;height:8px;background:%s"></span><span>%s</span></button>'%(esc(c.get("key","")),esc(c.get("color","#D6336C")),esc(c.get("label",""))))
        txt=txt.replace("{{filterPills}}","".join(pills))
    if "{{serviceStrips}}" in txt:
        cat_labels={c.get("key",""):c.get("label","") for c in cfg.get("categories",[])}; strips=[]; cat_colors={c.get("key",""):c.get("color","") for c in cfg.get("categories",[])}
        for _si, s in enumerate(cfg["services"]):
            t=render_file("service-strip.html",{"linkStripExtraClass":""})
            t=t.replace("{{category}}",esc(s.get("category",""))).replace("{{title}}",esc(s.get("title",""))).replace("{{optionsPipe}}",esc("|".join((o.get("label","") if isinstance(o,dict) else str(o)) for o in (s.get("options") or [])))).replace("{{price}}",esc(format_price(s.get("price",""), s.get("priceType","fixed")))).replace("{{duration}}",esc(s.get("duration",""))).replace("{{image}}",esc(s.get("image","image1.jpg"))).replace("{{desc}}",esc(s.get("desc",""))).replace("{{includesPipe}}",esc("|".join(s.get("includes") or []))).replace("{{waEncoded}}",urllib.parse.quote(s.get("wa",""))).replace("{{categoryLabel}}",esc(cat_labels.get(s["category"],s["category"].title()))).replace("{{categoryColor}}",esc(cat_colors.get(s.get("category",""),"#D6336C")))
            if layout["stripStyle"]=="cards":
                t=t.replace('<div class="strip-top">','<img class="strip-image" src="%s" alt="" loading="lazy"><div class="strip-body"><div class="strip-top">'%esc(s.get("image","")),1).replace('</article>','</div></article>')
            # Priced data for the pop-up: base price (raw number, or "" for POA),
            # priced options + add-ons as JSON. Old popup.js ignores these;
            # the patched popup.js reads them. Injected into the strip's root tag.
            _attrs=' data-base-price="%s" data-options-priced="%s" data-addons="%s"'%(
                ("%g"%s["_basePriceNum"] if s["_basePriceNum"] is not None else ""),
                esc(json.dumps(s["_optionsPriced"])), esc(json.dumps(s["_addons"])))
            _attrs+=' data-disclaimer="%s"'%esc(s["_disclaimer"])
            _attrs+=' data-banking="%s"'%esc(json.dumps(_banking_cfg))
            # Per-card font sizes: data-fs-* is read by the pop-up, the inline
            # vars restyle this card only (CSS vars inherit down the card).
            _fs_parts=[]
            for _fk,_dat,_var in (("title","fs-title","card-title"),("desc","fs-desc","card-text"),("disclaimer","fs-disclaimer",None)):
                _tv=textSizes.get("services.%d.%s"%(_si,_fk))
                if _tv is None: continue
                try: _tv=valid_size(_tv, 14)
                except (TypeError, ValueError): continue
                _attrs+=' data-%s="%g"'%(_dat,_tv)
                if _var: _fs_parts.append("--fs-%s:%gpx"%(_var,_tv))
            if _fs_parts: _attrs+=' style="%s"'%";".join(_fs_parts)
            _t2=re.sub(r'^(\s*<[a-zA-Z][^>]*?)(>)', lambda m: m.group(1)+_attrs+m.group(2), t, count=1)
            strips.append(_t2 if _t2!=t else t)
        txt=txt.replace("{{serviceStrips}}","".join(strips))
    for _k,_v in (ctx or {}).items(): txt=txt.replace("{{"+_k+"}}", _v)
    flat={"brand.name":cfg["brand"]["name"],"brand.nameUpper":cfg["brand"]["nameUpper"],"brand.monogram":cfg["brand"]["monogram"],"brand.subtitle":cfg["brand"]["subtitle"],"brand.tagline":(cfg["hero"]["taglines"] or [cfg["brand"]["tagline"]])[0],"brand.location":cfg["brand"]["location"],"brand.footerLine":cfg["brand"]["footerLine"],"brand.year":str(cfg["brand"]["year"]),"meta.title":cfg["meta"]["title"],"meta.description":cfg["meta"]["description"],"theme.accentDark":cfg["theme"]["accentDark"],"theme.accentLight":cfg["theme"]["accentLight"],"links.instagram":cfg["links"]["instagram"],"links.facebook":cfg["links"]["facebook"],"links.whatsappNumber":cfg["links"]["whatsappNumber"],"links.whatsappGreetingEncoded":urllib.parse.quote(cfg["links"]["whatsappGreeting"]),"links.priceList":cfg["links"]["priceList"],"links.gallery":cfg["links"]["gallery"],"contact.heading":cfg["contact"]["heading"],"contact.text":cfg["contact"]["text"],"sections.servicesTitle":sections["servicesTitle"],"serviceCount":str(len(cfg["services"])),"firstServiceImage":(cfg["services"][0] or {}).get("image","image1.jpg") if cfg["services"] else "image1.jpg","firstServiceTitle":(cfg["services"][0] or {}).get("title","") if cfg["services"] else "","firstServicePrice":format_price((cfg["services"][0] or {}).get("price",""), (cfg["services"][0] or {}).get("priceType","fixed")) if cfg["services"] else "","firstServiceDesc":(cfg["services"][0] or {}).get("desc","") if cfg["services"] else "","firstServiceDuration":(cfg["services"][0] or {}).get("duration","") if cfg["services"] else "","firstCategoryLabel":{c.get("key",""):c.get("label","") for c in cfg.get("categories",[])}.get(cfg["services"][0]["category"],"") if cfg["services"] else "","linkStripExtraClass":(ctx or {}).get("linkStripExtraClass",""),"pricing.currencySymbol":cfg.get("pricing",{}).get("currencySymbol","R"),"pricing.priceNote":cfg.get("pricing",{}).get("priceNote",""),"booking.depositAmount":format_price(cfg.get("booking",{}).get("depositAmount",""),"fixed") if cfg.get("booking",{}).get("depositAmount") else "","booking.depositNote":cfg.get("booking",{}).get("depositNote",""),"design.bgDark":design["colors"]["dark"]["bg"],"design.fgDark":design["colors"]["dark"]["fg"],"design.mutedDark":design["colors"]["dark"]["muted"],"design.lineDark":design["colors"]["dark"]["line"],"design.hoverDark":design["colors"]["dark"]["hover"],"design.chipDark":design["colors"]["dark"]["chip"],"design.accentDark":design["colors"]["dark"]["accent"],"design.bgLight":design["colors"]["light"]["bg"],"design.fgLight":design["colors"]["light"]["fg"],"design.mutedLight":design["colors"]["light"]["muted"],"design.lineLight":design["colors"]["light"]["line"],"design.hoverLight":design["colors"]["light"]["hover"],"design.chipLight":design["colors"]["light"]["chip"],"design.accentLight":design["colors"]["light"]["accent"],"design.cornerRadius":design["cornerRadius"],"design.headingFont":design["headingFont"],"design.brandFont":design["brandFont"],"design.heroFont":design["heroFont"],"design.brandTracking":design["brandTracking"],"design.brandLeading":design["brandLeading"],"design.heroLeading":design["heroLeading"],"design.brandWordmark":design["brandWordmark"],"design.bodyFont":design["bodyFont"],"design.heroHeight":design["heroHeight"],"design.lineStyle":design["lineStyle"],"design.lineWidth":design["lineWidth"],"design.fsBrand":("%gpx"%fontSizes["brand"]),"design.fsHero":("%gpx"%fontSizes["hero"]),"design.fsSectionTitle":("%gpx"%fontSizes["sectionTitle"]),"design.fsCardTitle":("%gpx"%fontSizes["cardTitle"]),"design.fsCardText":("%gpx"%fontSizes["cardText"]),"design.fsCardMeta":("%gpx"%fontSizes["cardMeta"]),"design.fsPopupTitle":("%gpx"%fontSizes["popupTitle"]),"design.fsPopupText":("%gpx"%fontSizes["popupText"]),"design.fsButton":("%gpx"%fontSizes["button"]),"design.fsSmallPrint":("%gpx"%fontSizes["smallPrint"]),"design.fsBody":("%gpx"%fontSizes["body"]),"layout.maxWidth":layout["maxWidth"],"layout.popupMaxWidth":layout["popupMaxWidth"],"layout.popupAspect":layout["popupAspect"],"labels.navAbout":labels["navAbout"],"labels.navServices":labels["navServices"],"labels.navContact":labels["navContact"],"labels.bookButton":labels["bookButton"],"labels.tapToView":labels["tapToView"],"labels.whatsIncluded":labels["whatsIncluded"],"labels.durationLabel":labels["durationLabel"],"labels.fromLabel":labels["fromLabel"],"labels.searchPlaceholder":labels["searchPlaceholder"],"labels.showing":labels["showing"],"labels.ofWord":labels["ofWord"],"labels.servicesWordLower":labels["servicesWordLower"],"labels.tapStripHint":labels["tapStripHint"],"labels.noServicesInCategory":labels["noServicesInCategory"],"sections.servicesTitle":sections["servicesTitle"],"stripListClass":"is-cards" if layout.get("stripStyle")=="cards" else "","contact.hours":cfg.get("contact",{}).get("hours",""),"contact.address":cfg.get("contact",{}).get("address",""),"contact.phone":cfg.get("contact",{}).get("phone","")}
    for k,v in flat.items(): txt=txt.replace("{{"+k+"}}",esc(v) if k!="links.whatsappGreetingEncoded" else v)
    # Layout unity: every component was authored at 760px. Rewrite that ONE width to the
    # config's layout.maxWidth so header / rails / sections can never drift apart.
    txt=txt.replace("max-w-[760px]", "page-col")
    txt=txt.replace("max-w-[560px]", "popup-width").replace("aspect-[16/9]", "popup-photo")
    # Nav labels come from config, not from the component file.
    txt=txt.replace(">Book on WhatsApp <", ">"+esc(labels["bookButton"] if booking["channel"]=="whatsapp" or labels["bookButton"]!="Book on WhatsApp" else {"phone":"Call to book","email":"Email to book","form":"Book online"}.get(booking["channel"],"Book"))+" <")
    txt=txt.replace(">About<", ">"+esc(labels["navAbout"])+"<").replace(">Services<", ">"+esc(labels["navServices"])+"<").replace(">Contact<", ">"+esc(labels["navContact"])+"<")
    return txt
css=render_file("theme.css")+"\n"+render_file("responsive.css")+"\n"+render_file("typography.css")+"\n"+render_file("refinements.css"); rails_html=("<div id=\"site-rails\" class=\"pointer-events-none fixed inset-y-0 left-1/2 w-full max-w-["+layout["maxWidth"]+"] -translate-x-1/2 z-0\"></div>" if layout["rails"] else ""); rails_html=re.sub(r"max-w-\[[^\]]+\]", "page-col", rails_html); _parts=[]
if sections["showHero"]: _parts.append("hero.html")
if sections["showLinks"]: _parts.append("about.html")
if sections["showServices"]: _parts.append("services-section.html")
if sections["showContact"]: _parts.append("contact.html")
header_html=render_file("header.html")
for _flag,_anchor in [("showLinks","about"),("showServices","cards"),("showContact","contact")]:
    if not sections[_flag]: header_html=re.sub(r'<a href="#'+_anchor+r'"[^>]*>.*?</a>','',header_html)
if not sections["showHero"]: header_html=header_html.replace('href="#hero"','href="#site-top"')
_gallery_active=any(l["url"]=="#gallery" for l in _normalise_contact_links()[1]) and (sections["showLinks"] or sections["showServices"])
_gallery_html=""
if _gallery_active:
    _gallery_html='<section id="gallery" aria-labelledby="gallery-heading"><div class="page-col gallery-inner"><h2 id="gallery-heading">Gallery</h2><p>Explore our nail inspiration.</p><div class="gallery-grid">'+''.join('<figure><img src="%s" alt="%s" loading="lazy"><figcaption>%s</figcaption></figure>'%(esc(src),esc(alt),esc(alt)) for src,alt in gallery_images())+'</div></div></section>'
body=header_html+"".join(render_file(n) for n in _parts)+_gallery_html+render_file("footer.html"); popup=render_file("popup.html")
if design.get("heroMode")=="single":
    body=re.sub(r'<button id="(?:prev|next)-slide".*?</button>','',body,flags=re.S)
    body=re.sub(r'<button class="cover-dot.*?</button>','',body,flags=re.S)
# Add-ons live here: a checkbox list + a live Total row, injected right after
# the options container in popup.html (which has no add-ons markup of its own).
_addons_html='<div id="popup-schedule-wrap"><h4 class="mt-5 mb-2 text-[10px] tracking-[0.14em] uppercase text-[var(--muted)]">Pick your appointment</h4><div class="popup-schedule"><label class="popup-schedule-field">Date<input type="date" id="popup-appt-date"></label><label class="popup-schedule-field">Time<select id="popup-appt-time"><option value="">Any time</option><option value="08:00">08:00</option><option value="09:00">09:00</option><option value="10:00">10:00</option><option value="11:00">11:00</option><option value="12:00">12:00</option><option value="13:00">13:00</option><option value="14:00">14:00</option><option value="15:00">15:00</option><option value="16:00">16:00</option><option value="17:00">17:00</option></select></label></div><p class="popup-appt-note">Your date shows on the quote and in your WhatsApp message.</p></div><div id="popup-addons-wrap"><h4 class="mt-5 mb-2 text-[10px] tracking-[0.14em] uppercase text-[var(--muted)]">Add extra services</h4><div id="popup-addons" role="group" aria-label="Add extra services"></div></div><div id="popup-total-row" class="mt-4 flex items-baseline justify-between gap-4 border-t border-[var(--line)] pt-3"><span class="text-sm text-[var(--muted)]">Total</span><span id="popup-total" class="text-base font-semibold text-[var(--fg)]"></span></div>' + '<div id="popup-ref-row" style="display:none" class="popup-ref-row">Quote ref: <span id="popup-ref"></span></div><div id="popup-disclaimer-wrap"><h4 class="mt-5 mb-2 text-[10px] tracking-[0.14em] uppercase text-[var(--muted)]">Good to know</h4><p id="popup-disclaimer" class="popup-disclaimer"></p></div><button type="button" id="popup-quote" class="popup-quote-btn">Download quote (PDF)</button><div class="popup-howto"><h4 class="mt-5 mb-2 text-[10px] tracking-[0.14em] uppercase text-[var(--muted)]">How booking works</h4><ol class="popup-howto-list"><li>Pick your appointment date &amp; time above.</li><li>Download your quote (PDF).</li><li>Tap Book on WhatsApp, then attach the quote PDF to your message — the shop owner receives the same copy with your booking request.</li></ol><p class="popup-howto-note">WhatsApp cannot attach the file automatically, so please attach it before you send.</p></div>'
_m=re.search(r'(<ul id="popup-includes"[^>]*></ul>)', popup)
if _m: popup=popup[:_m.end()]+_addons_html+popup[_m.end():]
def load_js(name):
    js=open(os.path.join(BASE,"js",name), encoding="utf-8").read()
    if name=="filter.js" and not sections["showServices"]: return ""
    if name=="slider.js" and (not sections["showHero"] or design.get("heroMode")=="single" or len(cfg["hero"]["slides"])<2): return ""
    if name=="popup.js" and not sections["showServices"]: return ""
    if name=="popup.js":
        # --- PRICED OPTIONS + ADD-ONS: replace the whole option/book block ---
        # Old popup.js: options were bare words, price never moved, Book only
        # appended the option name. New behaviour: an option can carry a full
        # price or a +delta; add-ons are checkboxes, each adding its price;
        # the Total line and the WhatsApp message carry the full breakdown.
        _priced_js = r'''
    const escapeText = x => String(x??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
    const addonsEl = document.getElementById('popup-addons');
    const disclaimerEl = document.getElementById('popup-disclaimer');
    const disclaimerWrap = document.getElementById('popup-disclaimer-wrap');
    const quoteEl = document.getElementById('popup-quote');
    let curDisclaimer = '', curDuration = '', curRef = '';
    const refRowEl = document.getElementById('popup-ref-row');
    const refEl = document.getElementById('popup-ref');
    function nextRef(){
      var seq = 0;
      try { seq = parseInt(localStorage.getItem('reach_quote_seq') || '0', 10) || 0; } catch(e){}
      seq += 1;
      try { localStorage.setItem('reach_quote_seq', String(seq)); } catch(e){}
      var d = new Date();
      var ymd = d.getFullYear() + ('0' + (d.getMonth() + 1)).slice(-2) + ('0' + d.getDate()).slice(-2);
      return 'TR-' + ymd + '-' + ('000' + seq).slice(-4);
    }
    let curBanking = null;
    function renderBanking(jsonStr){
      // Banking details are PDF-only: never rendered on the card.
      // This just holds them so downloadQuote() can print them.
      try { curBanking = JSON.parse(jsonStr || ''); } catch(e){ curBanking = null; }
    }
    function renderDisclaimer(text){

      curDisclaimer = text || '';
      if (!disclaimerEl) return;
      disclaimerEl.textContent = curDisclaimer;
      if (disclaimerWrap) disclaimerWrap.style.display = curDisclaimer ? '' : 'none';
    }
    const apptDateEl = document.getElementById('popup-appt-date');
    const apptTimeEl = document.getElementById('popup-appt-time');
    let curApptDate = '', curApptTime = '';
    function apptLabel(){
      if (!curApptDate) return '';
      var d = new Date(curApptDate + 'T12:00:00');
      var s = d.toLocaleDateString('en-ZA', { weekday:'short', day:'numeric', month:'long', year:'numeric' });
      return s + (curApptTime ? ' at ' + curApptTime : '');
    }
    function resetScheduler(){
      curApptDate = ''; curApptTime = '';
      if (apptDateEl) { apptDateEl.value = ''; var _t = new Date(); apptDateEl.min = _t.getFullYear() + '-' + ('0' + (_t.getMonth() + 1)).slice(-2) + '-' + ('0' + _t.getDate()).slice(-2); }
      if (apptTimeEl) apptTimeEl.value = '';
    }
    if (apptDateEl && !apptDateEl.dataset.wired) { apptDateEl.dataset.wired = '1'; apptDateEl.addEventListener('change', function(){ curApptDate = apptDateEl.value; updateBook(); }); }
    if (apptTimeEl && !apptTimeEl.dataset.wired) { apptTimeEl.dataset.wired = '1'; apptTimeEl.addEventListener('change', function(){ curApptTime = apptTimeEl.value; updateBook(); }); }
    function pdfEsc(s){ return String(s||'').split('').map(function(c){ var n=c.charCodeAt(0); if (n<32||n>126) return '-'; return (c==='\\'||c==='('||c===')') ? '\\'+c : c; }).join(''); }
    function pdfWrap(text, max){
      var words = String(text||'').split(/\s+/), lines = [], line = '';
      words.forEach(function(w){ if ((line + ' ' + w).trim().length > max && line) { lines.push(line); line = w; } else { line = (line + ' ' + w).trim(); } });
      if (line) lines.push(line); return lines;
    }
    function downloadQuote(){
      curRef = nextRef();
      updateBook();
      if (refEl) refEl.textContent = curRef;
      if (refRowEl) refRowEl.style.display = '';
      var r = calcTotal();
      var totalText = r.total !== null ? fmtAmt(r.total) : 'Price on request' + (r.extra > 0 ? ' + ' + fmtAmt(r.extra) + ' extras' : '');
      var dateStr = new Date().toLocaleDateString('en-ZA', { day:'numeric', month:'long', year:'numeric' });
      // --- tiny PDF drawing helpers (points, A4 595 x 842, origin bottom-left) ---
      var S = '';
      function T(x, y, size, bold, cr, cg, cb, text){ S += 'BT /' + (bold ? 'F2' : 'F1') + ' ' + size + ' Tf ' + cr + ' ' + cg + ' ' + cb + ' rg ' + x + ' ' + y + ' Td (' + pdfEsc(text) + ') Tj ET\n'; }
      function R(x, y, w, h, cr, cg, cb){ S += cr + ' ' + cg + ' ' + cb + ' rg ' + x + ' ' + y + ' ' + w + ' ' + h + ' re f\n'; }
      function LN(x1, y1, x2, y2, grey){ S += grey + ' ' + grey + ' ' + grey + ' RG 0.5 w ' + x1 + ' ' + y1 + ' m ' + x2 + ' ' + y2 + ' l S\n'; }
      function W(text, size, bold){ return text.length * size * (bold ? 0.58 : 0.52); }  // rough Helvetica width
      var GOLD = [0.73, 0.64, 0.48], DARK = [0.06, 0.06, 0.06], MID = [0.35, 0.35, 0.35], LIGHT = [0.95, 0.95, 0.95], WHITE = [1, 1, 1];
      var LM = 48, RM = 547, y;
      // Header: gold bar
      R(0, 792, 595, 50, GOLD[0], GOLD[1], GOLD[2]);
      T(48, 812, 20, true, WHITE[0], WHITE[1], WHITE[2], '__BRAND_NAME__');
      T(48, 798, 9, false, WHITE[0], WHITE[1], WHITE[2], '__BRAND_LOCATION__');
      T(RM - W('CAPE TOWN', 9, true), 798, 9, true, WHITE[0], WHITE[1], WHITE[2], 'CAPE TOWN');
      // Title + ref box
      T(LM, 752, 26, true, DARK[0], DARK[1], DARK[2], 'QUOTE');
      T(LM, 734, 10, false, MID[0], MID[1], MID[2], 'Please quote this reference when booking.');
      T(RM - W('Quote ref: ' + curRef, 10, true), 752, 10, true, DARK[0], DARK[1], DARK[2], 'Quote ref: ' + curRef);
      T(RM - W('Date: ' + dateStr, 10, false), 734, 10, false, MID[0], MID[1], MID[2], 'Date: ' + dateStr);
      LN(LM, 718, RM, 718, 0.8);
      // Service
      y = 696;
      T(LM, y, 9, false, MID[0], MID[1], MID[2], 'SERVICE'); y -= 18;
      T(LM, y, 14, true, DARK[0], DARK[1], DARK[2], titleEl ? titleEl.textContent : ''); y -= 8;
      if (curDuration) { y -= 14; T(LM, y, 10, false, MID[0], MID[1], MID[2], 'Duration: ' + curDuration); }
      if (apptLabel()) { y -= 14; T(LM, y, 10, true, DARK[0], DARK[1], DARK[2], 'Appointment: ' + apptLabel()); }
      // Line items table
      var items = [];
      if (curOpt) items.push([curOpt.label, optTotal(curOpt) === null ? 'On request' : fmtAmt(optTotal(curOpt))]);
      else items.push([titleEl.textContent, basePrice === null ? 'On request' : fmtAmt(basePrice)]);
      curAddons.forEach(function(a){ items.push([a.label + ' (extra)', fmtAmt((a.price || 0) + (a.priceDelta || 0))]); });
      y -= 30;
      R(LM, y - 6, RM - LM, 22, DARK[0], DARK[1], DARK[2]);
      T(LM + 10, y, 9, true, WHITE[0], WHITE[1], WHITE[2], 'DESCRIPTION');
      T(RM - 10 - W('AMOUNT', 9, true), y, 9, true, WHITE[0], WHITE[1], WHITE[2], 'AMOUNT');
      y -= 24;
      items.forEach(function(it, i){
        if (i % 2 === 1) R(LM, y - 6, RM - LM, 22, LIGHT[0], LIGHT[1], LIGHT[2]);
        T(LM + 10, y, 10, false, DARK[0], DARK[1], DARK[2], it[0]);
        T(RM - 10 - W(it[1], 10, false), y, 10, false, DARK[0], DARK[1], DARK[2], it[1]);
        y -= 24;
      });
      LN(LM, y + 8, RM, y + 8, 0.8);
      // Total row
      y -= 6;
      R(LM, y - 8, RM - LM, 28, 0.96, 0.93, 0.87);
      T(LM + 10, y, 11, true, DARK[0], DARK[1], DARK[2], 'TOTAL');
      T(RM - 10 - W(totalText, 11, true), y, 11, true, DARK[0], DARK[1], DARK[2], totalText);
      y -= 44;
      // Good to know box
      if (curDisclaimer) {
        var lines = pdfWrap(curDisclaimer, 82);
        var boxH = 34 + lines.length * 14;
        R(LM, y - boxH + 20, RM - LM, boxH, LIGHT[0], LIGHT[1], LIGHT[2]);
        T(LM + 10, y, 9, true, DARK[0], DARK[1], DARK[2], 'GOOD TO KNOW');
        y -= 16;
        lines.forEach(function(l){ T(LM + 10, y, 9.5, false, MID[0], MID[1], MID[2], l); y -= 14; });
        y -= 14;
      }
      // Pay instantly (only when banking is switched on in Studio)
      if (curBanking && curBanking.enabled) {
        y -= 8;
        T(LM, y, 9, true, DARK[0], DARK[1], DARK[2], 'PAY INSTANTLY WITH PAYSHAP'); y -= 16;
        pdfWrap(curBanking.promo || '', 82).forEach(function(l){ T(LM, y, 9.5, false, MID[0], MID[1], MID[2], l); y -= 14; });
        y -= 2;
        if (curBanking.payshapNumber) { T(LM, y, 12, true, GOLD[0], GOLD[1], GOLD[2], 'PayShap: ' + curBanking.payshapNumber); y -= 20; }
        [['Bank', curBanking.bankName], ['Account name', curBanking.accountName], ['Account number', curBanking.accountNumber], ['Branch code', curBanking.branchCode], ['Payment reference', curRef]].forEach(function(pair){
          if (pair[1]) { T(LM, y, 10, false, MID[0], MID[1], MID[2], pair[0] + ': ' + pair[1]); y -= 14; }
        });
        y -= 8;
      }
      // Footer
      LN(LM, 92, RM, 92, 0.8);
      T(LM, 74, 9, false, MID[0], MID[1], MID[2], 'This is a quote, not a confirmed booking. Send it on WhatsApp to confirm your appointment.');
      T(LM, 58, 9, false, MID[0], MID[1], MID[2], 'WhatsApp: +' + '__WA_NUMBER__' + '  |  Quote ref: ' + curRef);
      T(LM, 42, 9, true, GOLD[0], GOLD[1], GOLD[2], 'Thank you for choosing __BRAND_NAME__.');
      var objs = [];
      objs.push('<< /Type /Catalog /Pages 2 0 R >>');
      objs.push('<< /Type /Pages /Kids [3 0 R] /Count 1 >>');
      objs.push('<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 4 0 R /F2 5 0 R >> >> /Contents 6 0 R >>');
      objs.push('<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>');
      objs.push('<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold >>');
      objs.push('<< /Length ' + S.length + ' >>\nstream\n' + S + 'endstream');
      var pdf = '%PDF-1.4\n', offsets = [0];
      objs.forEach(function(o, i){
        offsets.push(pdf.length);
        pdf += (i + 1) + ' 0 obj\n' + o + '\nendobj\n';
      });
      var xrefAt = pdf.length, n = objs.length + 1;
      pdf += 'xref\n0 ' + n + '\n0000000000 65535 f \n';
      for (var k = 1; k < n; k++) { pdf += ('0000000000' + offsets[k]).slice(-10) + ' 00000 n \n'; }
      pdf += 'trailer\n<< /Size ' + n + ' /Root 1 0 R >>\nstartxref\n' + xrefAt + '\n%%EOF';
      var blob = new Blob([pdf], { type: 'application/pdf' });
      var a = document.createElement('a');
      a.href = URL.createObjectURL(blob);
      a.download = 'Quote - ' + curRef + ' - ' + (titleEl ? titleEl.textContent : 'service').replace(/[^A-Za-z0-9 ]/g, '').trim() + '.pdf';
      document.body.appendChild(a); a.click();
      setTimeout(function(){ URL.revokeObjectURL(a.href); a.remove(); }, 1000);
    }
    if (quoteEl && !quoteEl.dataset.wired) { quoteEl.dataset.wired = '1'; quoteEl.addEventListener('click', downloadQuote); }
    const addonsWrap = document.getElementById('popup-addons-wrap');
    const totalEl = document.getElementById('popup-total');
    let basePrice = null, baseIsFrom = false, curOpt = null, curAddons = [];
    const SYM = "__CURRENCY_SYMBOL__";
    function fmtAmt(n){ return SYM + (Math.round(n*100)/100).toFixed(2).replace(/\.00$/, ''); }
    function parsePriced(str, fallbackPipe){
      try { const j = JSON.parse(str||''); if (Array.isArray(j)) return j; } catch(e){}
      return (fallbackPipe||'').split('|').filter(Boolean).map(function(l){ return {label:l, price:null, priceDelta:null, desc:'', duration:''}; });
    }
    function optTotal(o){
      if (!o) return basePrice;
      if (o.price !== null && o.price !== undefined) return o.price;
      if (basePrice === null) return null;
      return basePrice + (o.priceDelta || 0);
    }
    function calcTotal(){
      var t = optTotal(curOpt);
      var extra = 0; curAddons.forEach(function(a){ extra += (a.price || 0) + (a.priceDelta || 0); });
      if (t === null) return { total: null, extra: extra };
      return { total: t + extra, extra: extra };
    }
    function renderTotal(){
      var r = calcTotal();
      if (r.total === null) {
        totalEl.textContent = r.extra > 0 ? 'Price on request + ' + fmtAmt(r.extra) + ' extras' : 'Price on request';
      } else {
        totalEl.textContent = (baseIsFrom && !(curOpt && curOpt.price !== null && curOpt.price !== undefined) ? 'From ' : '') + fmtAmt(r.total);
      }
      priceEl.textContent = totalEl.textContent;
      if (priceEl.parentElement && priceEl.parentElement.childNodes[0]) priceEl.parentElement.childNodes[0].textContent = '';
    }
    function updateBook(){
      var msg = baseWa || ("Booking request: " + titleEl.textContent);
      var parts = [];
      if (curOpt) parts.push(curOpt.label + (optTotal(curOpt) !== null ? ' (' + fmtAmt(optTotal(curOpt)) + ')' : ''));
      curAddons.forEach(function(a){ parts.push('+ ' + a.label + ' (' + fmtAmt((a.price || 0) + (a.priceDelta || 0)) + ')'); });
      if (parts.length) msg += ' — ' + parts.join(', ');
      var r = calcTotal();
      if (r.total !== null) msg += ' — Total: ' + (baseIsFrom && !(curOpt && curOpt.price != null) ? 'From ' : '') + fmtAmt(r.total);
      if (apptLabel()) msg += ' — Appointment: ' + apptLabel();
      if (curRef) msg += ' — Quote ref: ' + curRef;
      const channel = __CHANNEL_JSON__;
      bookEl.href = channel === 'phone' ? 'tel:' + __PHONE_JSON__ : channel === 'email' ? 'mailto:' + __EMAIL_JSON__ + '?subject=' + encodeURIComponent(msg) : channel === 'form' ? __FORM_JSON__ : 'https://wa.me/__WA_NUMBER__?text=' + encodeURIComponent(msg);
    }
    function renderOptions(str, pricedStr){
      var opts = parsePriced(pricedStr, str);
      optsEl.innerHTML = opts.map(function(o,i){
        var tag = (o.price !== null && o.price !== undefined) ? fmtAmt(o.price)
          : ((o.priceDelta) ? '+' + fmtAmt(o.priceDelta) : '');
        return '<button type="button" data-idx="'+i+'" class="'+OPT+(i===0?' is-active':'')+'" aria-pressed="'+(i===0?'true':'false')+'"><span>'+escapeText(o.label)+'</span>' + (tag ? '<span class="opt-price">'+tag+'</span>' : '') + '</button>';
      }).join('');
      curOpt = opts[0] || null;
      optsEl.style.display = opts.length ? '' : 'none';
      optsEl.querySelectorAll('.option-btn').forEach(function(b){ b.addEventListener('click', function(){
        optsEl.querySelectorAll('.option-btn').forEach(function(x){ x.classList.remove('is-active'); x.setAttribute('aria-pressed','false'); });
        b.classList.add('is-active'); b.setAttribute('aria-pressed','true');
        curOpt = opts[parseInt(b.dataset.idx, 10)] || null; renderTotal(); updateBook();
      }); });
      renderTotal(); updateBook();
    }
    function renderAddons(pricedStr){
      var items = [];
      try { items = JSON.parse(pricedStr||''); if (!Array.isArray(items)) items = []; } catch(e){ items = []; }
      curAddons = [];
      if (!addonsEl) return;
      if (!items.length) { if (addonsWrap) addonsWrap.style.display = 'none'; return; }
      if (addonsWrap) addonsWrap.style.display = '';
      addonsEl.innerHTML = items.map(function(a,i){
        var p = (a.price || 0) + (a.priceDelta || 0);
        return '<label class="addon-row"><input type="checkbox" data-idx="'+i+'"><span class="addon-box" aria-hidden="true"></span><span class="addon-label">'+escapeText(a.label)+(a.desc ? '<span class="addon-desc">'+escapeText(a.desc)+'</span>' : '')+'</span><span class="addon-price">'+(p ? '+' + fmtAmt(p) : '')+'</span></label>';
      }).join('');
      addonsEl.querySelectorAll('input[type="checkbox"]').forEach(function(cb){ cb.addEventListener('change', function(){
        curAddons = [];
        addonsEl.querySelectorAll('input[type="checkbox"]:checked').forEach(function(c){ curAddons.push(items[parseInt(c.dataset.idx, 10)]); });
        renderTotal(); updateBook();
      }); });
    }
'''
        # Swap the old updateBook + renderOptions for the priced versions, and
        # make open() feed them the priced data (base price + JSON attributes).
        js=re.sub(r"function updateBook\(\)\{.*?\n    \}", lambda _m: _priced_js.strip(), js, count=1, flags=re.S)  # lambda: replacement is literal — the PDF code is full of \\n / \\x escapes that re.sub would otherwise mangle
        js=re.sub(r"function renderOptions\(str\)\{.*?\n    \}", "", js, count=1, flags=re.S)
        js=js.replace("renderOptions(d.options);", "basePrice = (d.basePrice === '' || d.basePrice === undefined) ? null : parseFloat(d.basePrice); baseIsFrom = (d.price||'').indexOf('From ') === 0; curAddons = []; renderOptions(d.options, d.optionsPriced); renderAddons(d.addons); curRef = ''; if (refRowEl) refRowEl.style.display = 'none'; curDuration = d.duration || ''; renderDisclaimer(d.disclaimer); renderBanking(d.banking); resetScheduler(); updateBook(); if (d.fsTitle) titleEl.style.fontSize = d.fsTitle + 'px'; else titleEl.style.fontSize = ''; if (d.fsDesc) descEl.style.fontSize = d.fsDesc + 'px'; else descEl.style.fontSize = ''; var _dEl = document.getElementById('popup-disclaimer'); if (_dEl) { if (d.fsDisclaimer) _dEl.style.fontSize = d.fsDisclaimer + 'px'; else _dEl.style.fontSize = ''; }")
        js=js.replace("__CURRENCY_SYMBOL__", json.dumps(cfg.get("pricing",{}).get("currencySymbol","R") or "R")[1:-1].replace("'","\\'").replace("<","\\u003c"))
        js=js.replace("__BRAND_NAME__", json.dumps((cfg.get("brand",{}) or {}).get("nameUpper") or (cfg.get("brand",{}) or {}).get("name") or "Nail With Zee")[1:-1].replace("'","\\'").replace("<","\\u003c"))
        js=js.replace("__BRAND_LOCATION__", json.dumps((cfg.get("brand",{}) or {}).get("location") or (cfg.get("brand",{}) or {}).get("subtitle") or "")[1:-1].replace("'","\\'").replace("<","\\u003c"))

        # BUG 1 — scroll not reset: open() never touched panel.scrollTop, so if you
        # scrolled down inside one service and opened another, the new pop-up opened
        # scrolled halfway down. Reset it every time the pop-up opens.
        js=js.replace("document.body.style.overflow='hidden';", "document.body.style.overflow='hidden'; panel.scrollTop = 0;")
        # BUG 2 — the "From" word: popup.html hard-codes "From <price>", but
        # format_price() already returns "From R..." for priceType "from" and
        # "Price on request" for POA services. That produced "From From R..."
        # and the nonsense "From Price on request". Decide the word from the price:
        #   "Price on request" -> no "From"  |  "From R..." -> keep one "From"
        #   fixed "R..."         -> no "From" (a fixed price is not "from").
        js=js.replace("priceEl.textContent = d.price || '';",
            "var _rawPrice = (d.price || ''); var _isPoa = _rawPrice.indexOf('Price on request') === 0; var _isFrom = _rawPrice.indexOf('From ') === 0; priceEl.textContent = _isFrom ? _rawPrice.slice(5) : _rawPrice; if (priceEl.parentElement && priceEl.parentElement.childNodes[0]) priceEl.parentElement.childNodes[0].textContent = (_isFrom ? 'From ' : '');")
        # BUG 3 — empty options: a service with no options rendered an empty bordered
        # box. Hide the whole options row when there are no options.
        js=js.replace("currentOption = opts[0]||''; updateBook();",
            "currentOption = opts[0]||''; optsEl.style.display = opts.length ? '' : 'none'; updateBook();")
    for _token,_value in {"__CHANNEL_JSON__":booking["channel"],"__PHONE_JSON__":booking["phone"],"__EMAIL_JSON__":booking["email"],"__FORM_JSON__":booking["formUrl"] or "#contact", "__DEFAULT_THEME__":cfg["theme"]["defaultMode"]}.items():
        js=js.replace(_token,json.dumps(_value).replace("<","\\u003c"))
    js=js.replace("__TAGLINES__",json.dumps(cfg["hero"]["taglines"]).replace("<","\\u003c")).replace("__HERO_IMAGES__",json.dumps([s.get("image","image1.jpg") for s in cfg["hero"].get("slides",[])]).replace("<","\\u003c")).replace("__WA_NUMBER__",cfg["links"]["whatsappNumber"]).replace("__PILL_LABELS__",json.dumps({c.get("key",""):c.get("label","") for c in cfg.get("categories",[])}).replace("<","\\u003c"))
    js=js.replace("__SHOWING__",labels["showing"]).replace("__OF__",labels["ofWord"]).replace("__SERVICES__",labels["servicesWordLower"]).replace("__NOMATCH__",labels["noMatches"]).replace("__TRYANOTHER__",labels["tryAnother"]).replace("__NOSERVICES__",labels["noServicesInCategory"])
    js=js.replace("__SLIDER_INTERVAL__",str(design["sliderIntervalMs"])).replace("__BOOKING_CHANNEL__",booking["channel"]).replace("__BOOKING_PHONE__",booking.get("phone","")).replace("__BOOKING_EMAIL__",booking.get("email","")).replace("__BOOKING_FORM__",booking.get("formUrl") or "#contact")
    return js
scripts="\n".join("<script>\n%s\n</script>"%load_js(n) for n in ["theme.js","slider.js","filter.js","popup.js"])
out="""<!DOCTYPE html>
<html lang="en"><head>
  <script>/* theme-before-paint */try{document.documentElement.setAttribute('data-theme',(location.pathname.startsWith('/preview/')?'%s':localStorage.getItem('theme'))||'%s')}catch(e){document.documentElement.setAttribute('data-theme','%s')}</script>
  <meta charset="UTF-8" /><meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>%s</title><meta name="description" content="%s" /><link rel="icon" type="image/png" href="favicon.png" /><meta property="og:type" content="website" /><meta property="og:title" content="%s" /><meta property="og:description" content="%s" /><meta property="og:image" content="slide-flatlay.jpg" />
  <link rel="stylesheet" href="components/utilities.css">
  <link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  %s
  <style>%s</style></head>
<body id="site-top" class="bg-[var(--bg)] text-[var(--fg)] antialiased transition-colors duration-300"><div class="relative min-h-screen">%s
%s</div>
%s
%s</body></html>"""%(cfg["theme"]["defaultMode"],cfg["theme"]["defaultMode"],cfg["theme"]["defaultMode"],esc(cfg["meta"]["title"]),esc(cfg["meta"]["description"]),esc(cfg["meta"]["title"]),esc(cfg["meta"]["description"]),_font_links,css,rails_html,body,popup,scripts)
open(os.environ.get("ZEE_OUTPUT",os.path.join(BASE,"index.html")),"w", encoding="utf-8").write(out); print("Built index.html:",len(out),"bytes")
