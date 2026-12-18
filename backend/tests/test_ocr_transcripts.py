"""Tests for turning OCR'd audioscript pages into transcripts (no Tesseract needed)."""
from importers.ocr_pages import Label, Line
from importers.ocr_transcripts import assemble_transcripts, clean_line, is_noise


def line(y: int, text: str, x: int = 100) -> Line:
    return Line(x, y, x + 500, y + 30, text)


def test_clean_line_fixes_common_ocr_mistakes():
    assert clean_line("B_ Oh, no! | got  dressed") == "B Oh, no! I got dressed"


def test_noise_lines():
    for text in ("Unit 5", "nit 5", "130", "Audioscript 147", "Go to headwayonline.com to download", "4) ."):
        assert is_noise(text), text
    assert not is_noise("5 A Er, you might want to check your shirt's")


def test_transcripts_follow_labels_across_columns_and_pages():
    page_one = (145,
                [[Label(100, 200, 160, 240, "1.1")], [Label(900, 500, 960, 540, "1.2")]],
                [[line(50, "Audioscript"), line(205, "Interview with Kate Adie", x=170), line(260, "KA I think a lot")],
                 [line(100, "of people agree."), line(505, "Meeting people", x=970), line(560, "A Hello there!")]])
    page_two = (146, [[], []], [[line(80, "B Hi!"), line(120, "147")], []])
    result = assemble_transcripts([page_two, page_one])  # pages may arrive in any order
    assert result["1.1"] == ("Interview with Kate Adie", "KA I think a lot\nof people agree.")
    assert result["1.2"] == ("Meeting people", "A Hello there!\nB Hi!")


def test_script_beside_label_when_labels_have_no_titles():
    page = (125, [[Label(100, 200, 160, 240, "12.10"), Label(100, 300, 160, 340, "12.11")]],
            [[line(205, "I'd love to!", x=170), line(305, "A Shall we go?", x=170), line(350, "B Yes.")]])
    result = assemble_transcripts([page], labels_have_titles=False)
    assert result["12.10"] == ("", "I'd love to!")
    assert result["12.11"] == ("", "A Shall we go?\nB Yes.")
    # With titles on, a one-line script beside its label still becomes the text.
    assert assemble_transcripts([page])["12.10"] == ("I'd love to!", "I'd love to!")


def test_label_crop_keeps_digits_and_drops_page_margin():
    from PIL import Image, ImageDraw
    from importers.ocr_pages import label_to_black_on_white
    crop = Image.new("L", (60, 30), 255)  # white page margin around the label
    draw = ImageDraw.Draw(crop)
    draw.rectangle((4, 4, 55, 25), fill=60)  # coloured label box
    draw.rectangle((20, 10, 30, 20), fill=250)  # a white "digit"
    result = label_to_black_on_white(crop)
    assert result.getpixel((1, 1)) == 255  # margin stays white
    assert result.getpixel((25, 15)) == 0  # digit becomes black
    assert result.getpixel((8, 8)) == 255  # box background becomes white


def test_page_references_are_not_scripts():
    from importers.ocr_transcripts import looks_like_script
    assert not looks_like_script("°__ p107", 13)
    assert looks_like_script("A Shall we go to the cinema tonight? B Yes, good idea.", 6)
    assert not looks_like_script("p12", None)
