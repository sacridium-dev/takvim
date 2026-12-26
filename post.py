import io, json, os, subprocess, sys, time
from datetime import datetime
from zoneinfo import ZoneInfo
import requests
from PIL import Image, ImageDraw, ImageFont, ImageOps

AYLAR = "Ocak Şubat Mart Nisan Mayıs Haziran Temmuz Ağustos Eylül Ekim Kasım Aralık".split()
AY_BUYUK = "OCAK ŞUBAT MART NİSAN MAYIS HAZİRAN TEMMUZ AĞUSTOS EYLÜL EKİM KASIM ARALIK".split()
HAFTA = "PAZARTESİ SALI ÇARŞAMBA PERŞEMBE CUMA CUMARTESİ PAZAR".split()
KIRMIZI, KREM, KOYU, ALTIN = (190, 40, 45), (250, 246, 236), (22, 24, 34), (228, 190, 120)

def font(s, kalin="Bold"):
    yol = f"fonts/Poppins-{kalin}.ttf"
    if not os.path.exists(yol):
        os.makedirs("fonts", exist_ok=True)
        r = requests.get(f"https://raw.githubusercontent.com/google/fonts/main/ofl/poppins/Poppins-{kalin}.ttf", timeout=60)
        r.raise_for_status()
        open(yol, "wb").write(r.content)
    return ImageFont.truetype(yol, s)

def satirlar(d, metin, f, genislik):
    out = [""]
    for k in metin.split():
        dene = (out[-1] + " " + k).strip()
        if d.textlength(dene, font=f) > genislik and out[-1]:
            out.append(k)
        else:
            out[-1] = dene
    return out

NAVY, KIRMIZI2 = (24, 27, 74), (214, 40, 57)

def logo(boy):
    """Yuvarlak logo; profil fotoğrafı da budur."""
    S = 1080
    im = Image.new("RGB", (S, S), NAVY)
    d = ImageDraw.Draw(im)
    for r in range(760, 0, -8):   # ortaya doğru açılan lacivert
        k = 1 - r / 760
        d.ellipse((540 - r, 450 - r, 540 + r, 450 + r), fill=(int(20 + 36 * k), int(22 + 38 * k), int(62 + 90 * k)))
    d.ellipse((45, 45, 1035, 1035), outline="white", width=14)
    d.text((540, 385), "TAKVİM", font=font(205), fill="white", anchor="mm")
    d.text((540, 575), "YAPRAĞI", font=font(166), fill="white", anchor="mm")
    d.rounded_rectangle((380, 715, 700, 860), 72, fill=KIRMIZI2)
    d.text((540, 789), "TR", font=font(100), fill="white", anchor="mm")
    maske = Image.new("L", (S, S), 0)
    ImageDraw.Draw(maske).ellipse((0, 0, S - 1, S - 1), fill=255)
    out = im.convert("RGBA"); out.putalpha(maske)
    return out.resize((boy, boy), Image.LANCZOS)

def sadelestir(gun):
    """(yıl, olay cümlesi, açıklama) döndürür. Özel günlerde yıl None."""
    b, y = gun["baslik"], gun["yazi"]
    if b[:4].isdigit() and b[4:6] == ": ":
        return b[:4], b[6:].rstrip(".") + ".", y
    if y.startswith("Tarihte bugün, yıl "):
        return y.split()[-1].rstrip("."), b.rstrip(".") + ".", ""
    return None, b, y

def tasarla(foto, gun, tarih):
    im = ImageOps.fit(foto.convert("RGB"), (1080, 1920))
    mask = Image.new("L", (1, 1920))
    for y in range(1920):
        mask.putpixel((0, y), int(245 * min(1, max(0, (y - 750) / 550))))
    im.paste((72, 14, 24), (0, 0), mask.resize((1080, 1920)))
    d = ImageDraw.Draw(im)
    # soldaki beyaz şerit ve tarih rozeti
    d.rounded_rectangle((64, 270, 132, 1540), 34, fill="white")
    d.ellipse((34, 190, 214, 370), fill=KIRMIZI, outline="white", width=8)
    d.text((124, 262), str(tarih.day), font=font(74), fill="white", anchor="mm")
    d.text((124, 325), AY_BUYUK[tarih.month - 1], font=font(22), fill="white", anchor="mm")
    dikey = Image.new("RGBA", (560, 50))
    ImageDraw.Draw(dikey).text((0, 25), "TAKVİM YAPRAĞI  •  TÜRKİYE", font=font(26), fill=KOYU, anchor="lm")
    dikey = dikey.rotate(90, expand=True)
    im.paste(dikey, (73, 950), dikey)
    yil, olay, aciklama_ = sadelestir(gun)
    ust = f"Tarihte bugün, {yil} yılında:" if yil else "Bugünün anlamı:"
    for boy in (66, 58, 50):
        f = font(boy)
        baslik = satirlar(d, olay, f, 840)
        if len(baslik) <= 3:
            break
    fy = font(34, "Medium")
    yazi = satirlar(d, aciklama_, fy, 840) if aciklama_ else []
    y = 1540 - len(yazi) * 50 - len(baslik) * int(boy * 1.2) - 222
    d.text((174, y), f"Bugün {tarih.day} {AYLAR[tarih.month - 1]}", font=font(92), fill="white")
    y += 140
    d.text((178, y), ust, font=font(46, "Medium"), fill="white")
    y += 82
    for t in baslik:
        d.text((177, y), t, font=f, fill="white"); y += int(boy * 1.2)
    y += 14
    for t in yazi:
        d.text((180, y), t, font=fy, fill=(240, 226, 228)); y += 50
    d.text((180, 1590), "@takvimyapragi.tr", font=font(28, "Regular"), fill=(225, 200, 204), anchor="lm")
    return im

def video_yap(resim, video):
    """Resimden 8 saniyelik dikey Reels videosu yapar."""
    try:
        import imageio_ffmpeg
    except ImportError:
        subprocess.run([sys.executable, "-m", "pip", "install", "imageio-ffmpeg"], check=True)
        import imageio_ffmpeg
    subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-loop", "1", "-i", resim,
                    "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo",
                    "-vf", "format=yuv420p", "-r", "30", "-t", "8",
                    "-c:v", "libx264", "-c:a", "aac", "-movflags", "+faststart", video], check=True)

def aciklama(gun, tarih, sahibi):
    yil, olay, ek = sadelestir(gun)
    ust = f"Tarihte bugün, {yil} yılında: {olay}" if yil else f"Bugünün anlamı: {olay}"
    return (f"🗓️ Bugün {tarih.day} {AYLAR[tarih.month - 1]}\n\n{ust}\n{ek}\n\n"
            f"Takip et: @takvimyapragi.tr\n\n"
            f"#TakvimYaprağı #TarihteBugün #BugünNeGünü\n\nFotoğraf: {sahibi}")

def openverse_bul(ara):
    """Openverse: anahtar istemez, sadece kamu malı (CC0 / PDM) fotoğraflar."""
    bas = {"User-Agent": "takvimyapragi-bot/1.0"}
    for sorgu in (ara, ara.split()[0], "sky"):  # bulunamazsa daha genel ara
        r = requests.get("https://api.openverse.org/v1/images/", headers=bas, timeout=30,
                         params={"q": sorgu, "license": "cc0,pdm", "category": "photograph", "page_size": 20})
        r.raise_for_status()
        for p in r.json()["results"]:
            if (p.get("width") or 0) < 1000:
                continue
            try:
                veri = requests.get(p["url"], headers=bas, timeout=60)
                veri.raise_for_status()
                foto = Image.open(io.BytesIO(veri.content))
                foto.load()
            except Exception:
                continue  # açılmayan fotoğrafı atla
            return foto, p.get("creator") or "Bilinmiyor"
    sys.exit("Fotoğraf bulunamadı: " + ara)

def foto_bul(ara):
    """PIXABAY_KEY varsa Pixabay, yoksa veya sonuç çıkmazsa Openverse."""
    anahtar = os.environ.get("PIXABAY_KEY")
    if anahtar:
        r = requests.get("https://pixabay.com/api/", timeout=30,
                         params={"key": anahtar, "q": ara, "image_type": "photo", "safesearch": "true", "per_page": 15})
        r.raise_for_status()
        fotolar = r.json()["hits"]
        if fotolar:
            p = fotolar[datetime.now().toordinal() % len(fotolar)]
            veri = requests.get(p["largeImageURL"], timeout=60)
            veri.raise_for_status()
            return Image.open(io.BytesIO(veri.content)), p["user"] + " / Pixabay"
    foto, sahibi = openverse_bul(ara)
    return foto, sahibi + " / Openverse"

def istek(url, veri):
    r = requests.post(url, json=veri, timeout=60,
                      headers={"Authorization": "Bearer " + os.environ["BUFFER_KEY"]})
    if not r.ok:
        sys.exit(f"Buffer hatası {r.status_code}: {r.text}")
    c = r.json()
    if c.get("errors"):
        sys.exit("Buffer hatası: " + json.dumps(c["errors"], ensure_ascii=False))
    return c

def gql(sorgu, **degisken):
    return istek("https://api.buffer.com", {"query": sorgu, "variables": degisken})["data"]

def kanal_bul():
    for org in gql("{ account { organizations { id } } }")["account"]["organizations"]:
        kanallar = gql("query($o: OrganizationId!) { channels(input: {organizationId: $o}) { id service } }",
                       o=org["id"])["channels"]
        for k in kanallar:
            if k["service"] == "instagram":
                return org["id"], k["id"]
    sys.exit("Buffer'da bağlı Instagram hesabı bulunamadı.")

KULLANILAN = "out/sesler.txt"

def ses_sec(kanal):
    """Instagram'ın trend müziklerinden daha önce kullanılmamış birini seçer."""
    eski = open(KULLANILAN).read().split() if os.path.exists(KULLANILAN) else []
    try:
        c = gql("query($i: TrendingInstagramAudioInput!) { trendingInstagramAudio(input: $i) { __typename "
                "... on SearchInstagramAudioSuccess { audio { id title duration type displayArtist creatorUsername } } } }",
                i={"channelId": kanal, "audioType": "music"})["trendingInstagramAudio"]
    except SystemExit as hata:
        print("SES EKLENEMEDİ:", hata)
        return None
    if c["__typename"] != "SearchInstagramAudioSuccess":
        print("SES EKLENEMEDİ: Instagram, Buffer'a Facebook ile bağlı olmalı.", c["__typename"])
        return None
    for a in c["audio"]:
        if a["id"] not in eski:
            secim = {"audioId": a["id"], "title": a["title"], "duration": a["duration"], "type": a["type"]}
            for alan in ("displayArtist", "creatorUsername"):
                if a.get(alan):
                    secim[alan] = a[alan]
            return secim
    print("SES EKLENEMEDİ: listede kullanılmamış müzik kalmadı.")
    return None

def buffer_paylas(url, dosya, metin):
    org, kanal = kanal_bul()
    # 1) resmi Buffer'a yükle
    c = istek("https://uploads.buffer.com/uploads/url",
              {"url": url, "metadata": {"filename": dosya, "organizationId": org}})
    c = c.get("data", c)
    kimlik = c.get("id") or c.get("assetId") or (c.get("asset") or {}).get("id")
    if not kimlik:
        sys.exit("Resim yüklenemedi, Buffer cevabı: " + json.dumps(c))
    for _ in range(30):  # Buffer videoyu işleyene kadar bekle
        time.sleep(10)
        liste = gql("query($i: AssetsInput!) { assets(input: $i) { edges { node { id status } } } }",
                    i={"organizationId": org, "ids": [kimlik]})["assets"]["edges"]
        durum = liste[0]["node"]["status"] if liste else "processing"
        if durum == "failed":
            sys.exit("Buffer videoyu işleyemedi.")
        if durum == "ready":
            break
    # 2) hemen paylaş
    girdi = {"text": metin, "channelId": kanal, "schedulingType": "automatic", "mode": "shareNow",
             "assets": [{"video": {"id": kimlik, "metadata": {"thumbnailOffset": 1000}}}],
             "metadata": {"instagram": {"type": "reel", "shouldShareToFeed": True}}}
    ses = ses_sec(kanal)
    if ses:
        girdi["metadata"]["instagram"]["audio"] = ses
    sonuc = gql("mutation($i: CreatePostInput!) { createPost(input: $i) { "
                "... on PostActionSuccess { post { id } } ... on MutationError { message } } }", i=girdi)["createPost"]
    if "post" not in sonuc and ses:  # müzik kabul edilmezse sessiz paylaş
        print("SES EKLENEMEDİ:", sonuc.get("message"))
        del girdi["metadata"]["instagram"]["audio"]
        ses = None
        sonuc = gql("mutation($i: CreatePostInput!) { createPost(input: $i) { "
                    "... on PostActionSuccess { post { id } } ... on MutationError { message } } }", i=girdi)["createPost"]
    if "post" not in sonuc:
        sys.exit("Paylaşılamadı: " + str(sonuc.get("message")))
    if ses:
        with open(KULLANILAN, "a") as dosya_:
            dosya_.write(ses["audioId"] + "\n")
        print("Eklenen müzik:", ses["title"])

def git(*a):
    subprocess.run(["git", *a], check=True)

def main():
    tarih = datetime.now(ZoneInfo("Europe/Istanbul"))
    gun = json.load(open("gunler.json", encoding="utf-8")).get(tarih.strftime("%m-%d"))
    if not gun:  # özel gün yoksa sıradaki günlük kartı kullan
        liste = json.load(open("hergun.json", encoding="utf-8"))
        gun = liste[tarih.toordinal() % len(liste)]
    ad = tarih.strftime("out/%Y-%m-%d")
    if os.path.exists(ad + ".done"):
        print("Bugün zaten paylaşıldı.")
        return
    foto, sahibi = foto_bul(gun["ara"])
    os.makedirs("out", exist_ok=True)
    tasarla(foto, gun, tarih).save(ad + ".jpg", quality=92)

    video_yap(ad + ".jpg", ad + ".mp4")

    # Instagram resmi internetten çeker, bu yüzden önce depoya yüklüyoruz
    git("config", "user.name", "bot")
    git("config", "user.email", "bot@users.noreply.github.com")
    git("add", ad + ".jpg", ad + ".mp4"); git("commit", "--allow-empty", "-m", "resim"); git("push")
    sha = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    url = f"https://raw.githubusercontent.com/{os.environ['GITHUB_REPOSITORY']}/{sha}/{ad}.mp4"

    metin = aciklama(gun, tarih, sahibi)
    buffer_paylas(url, os.path.basename(ad + ".mp4"), metin)
    open(ad + ".done", "w").close()
    git("add", ad + ".done", *([KULLANILAN] if os.path.exists(KULLANILAN) else [])); git("commit", "-m", "paylasildi"); git("push")
    print("Paylaşıldı.")

if __name__ == "__main__":
    main()
