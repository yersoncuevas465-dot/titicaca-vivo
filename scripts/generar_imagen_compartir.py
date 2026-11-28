"""v2.14: la imagen que se ve al compartir un enlace de Titicaca Vivo (WhatsApp, Facebook...).

Open Graph pide una imagen de 1200×630. Se dibuja con Pillow (ya está en el proyecto): el cielo
del amanecer, el Inti, la cordillera, el lago con su brillo, el sello del logo y el nombre.
No cuenta en el peso de las páginas: la página solo la nombra en <meta property="og:image">.

Uso (desde la carpeta titicaca_vivo):  python scripts/generar_imagen_compartir.py
"""

from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

RAIZ = Path(__file__).resolve().parent.parent
SALIDA = RAIZ / "app" / "estaticos" / "img" / "compartir.jpg"
ANCHO, ALTO = 1200, 630
FUENTES = Path("C:/Windows/Fonts")


def fuente(nombre, tamano):
    """Georgia y Segoe UI si están (Windows); si no, la letra que trae Pillow."""
    try:
        return ImageFont.truetype(str(FUENTES / nombre), tamano)
    except OSError:
        return ImageFont.load_default(tamano)


def mezcla(a, b, t):
    return tuple(round(x + (y - x) * t) for x, y in zip(a, b, strict=True))


def main():
    imagen = Image.new("RGB", (ANCHO, ALTO))
    dibujo = ImageDraw.Draw(imagen)
    # Cielo del amanecer: del ciruela de arriba al durazno del horizonte
    arriba, horizonte = (43, 29, 70), (242, 163, 123)
    for y in range(400):
        dibujo.line([(0, y), (ANCHO, y)], fill=mezcla(arriba, horizonte, (y / 400) ** 1.6))
    # El Inti con su halo (borroso) y la cordillera delante
    halo = Image.new("RGBA", (ANCHO, ALTO), (0, 0, 0, 0))
    ImageDraw.Draw(halo).ellipse((780, 170, 1080, 470), fill=(255, 210, 122, 150))
    halo = halo.filter(ImageFilter.GaussianBlur(40))
    imagen.paste(halo, (0, 0), halo)
    dibujo.ellipse((870, 260, 990, 380), fill=(255, 214, 140))
    cerros = [(0, 400), (90, 330), (170, 360), (270, 280), (350, 330), (450, 250), (560, 330),
              (660, 270), (760, 320), (860, 290), (960, 330), (1060, 300), (1200, 340),
              (1200, 410), (0, 410)]
    dibujo.polygon(cerros, fill=(122, 90, 134))
    nieve = (247, 237, 230)
    dibujo.polygon([(450, 250), (418, 290), (436, 286), (452, 296), (470, 284), (488, 292)],
                   fill=nieve)
    dibujo.polygon([(270, 280), (246, 312), (262, 308), (276, 316), (292, 306)], fill=nieve)
    # El lago: de violeta a tinta, con el brillo del sol en el agua
    for y in range(400, ALTO):
        color = mezcla((143, 110, 142), (42, 18, 32), (y - 400) / 230)
        dibujo.line([(0, y), (ANCHO, y)], fill=color)
    for i, ancho in enumerate((150, 110, 80, 50, 30)):
        y = 418 + i * 34
        dibujo.ellipse((930 - ancho, y, 930 + ancho, y + 7), fill=(255, 214, 140))
    # Velo a la izquierda (ahí va el texto) y el sello del logo
    velo = Image.new("RGBA", (ANCHO, ALTO), (0, 0, 0, 0))
    vd = ImageDraw.Draw(velo)
    for x in range(760):
        vd.line([(x, 0), (x, ALTO)], fill=(42, 18, 32, round(215 * (1 - x / 760) ** 1.2)))
    imagen.paste(velo, (0, 0), velo)
    sello = Image.open(RAIZ / "app" / "estaticos" / "img" / "icono-512.png").convert("RGBA")
    sello = sello.resize((150, 150))
    imagen.paste(sello, (70, 70), sello)
    dibujo = ImageDraw.Draw(imagen)
    dibujo.text((70, 250), "Titicaca Vivo", font=fuente("georgiab.ttf", 96), fill=(254, 249, 243))
    dibujo.text((74, 372), "Salidas en lancha y turismo vivencial", font=fuente("segoeui.ttf", 40),
                fill=(255, 243, 232))
    dibujo.text((74, 430), "Lago Titicaca · Puno · 3 812 m", font=fuente("segoeuib.ttf", 34),
                fill=(255, 217, 184))
    imagen.save(SALIDA, "JPEG", quality=84, optimize=True, progressive=True)
    print(f"Listo: {SALIDA.relative_to(RAIZ)} ({SALIDA.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
