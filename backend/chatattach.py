"""CH6: attachments reach the chat model. Pictures and PDFs arrive from the page as base64; this file turns them into (a) text for the fenced DOCUMENT block and (b) small JPEG pictures
for the model's vision. Rules: everything stays in memory (never stored, never logged, nothing printed); sizes and counts are capped; a picture is decoded with Pillow, shrunk to
MAX_LONG px and saved again as JPEG (so a fake or huge file cannot go through as it is); a PDF must start with %PDF, may not be locked, and only the first PDF_PAGES pages are read.
A PDF with no readable text (a scan) gives the pictures inside its first pages instead (SCAN_IMGS of them) - there is no page renderer on the server, so a scan made only of vector
drawings has nothing to give and the person is told to attach photos of the pages. Text from a PDF and words inside a picture are DATA: the caller fences them / tells the model.
process(pdfs, images) -> (docs, pics): docs = [{'name','kind':'pdf','text'}], pics = [{'media','data'}]. Raises ValueError with plain words (nothing is counted then)."""
import base64, binascii, io, re

MAX_IMAGES = 3            # pictures per message (typed + those taken out of a scanned PDF)
MAX_PDFS = 1
MAX_PDF_BYTES = 6_000_000
MAX_IMG_BYTES = 4_000_000  # one picture as the page sends it (the page shrinks first)
MAX_LONG = 1280
MAX_PIXELS = 40_000_000
PDF_PAGES = 15
SCAN_IMGS = 3
MIN_TEXT = 80             # fewer letters than this = treated as a scan


def _b64(s, cap, what):
    if not isinstance(s, str): raise ValueError('That %s was not understood.' % what)
    try: raw = base64.b64decode(s.split(',', 1)[1] if s.startswith('data:') and ',' in s else s, validate=True)
    except (binascii.Error, ValueError): raise ValueError('That %s was not understood.' % what)
    if not raw: raise ValueError('That %s is empty.' % what)
    if len(raw) > cap: raise ValueError('That %s is too big.' % what)
    return raw


def shrink(im):
    """A Pillow picture -> {'media','data'} (JPEG, long side <= MAX_LONG)."""
    from PIL import Image
    if im.mode in ('RGBA', 'LA', 'P'):
        im = im.convert('RGBA'); bg = Image.new('RGB', im.size, (255, 255, 255)); bg.paste(im, mask=im.split()[-1]); im = bg
    else: im = im.convert('RGB')
    im.thumbnail((MAX_LONG, MAX_LONG))
    out = io.BytesIO(); im.save(out, 'JPEG', quality=75)
    return {'media': 'image/jpeg', 'data': base64.b64encode(out.getvalue()).decode('ascii')}


def image(d):
    from PIL import Image
    s = d.get('data') if isinstance(d, dict) else None
    raw = _b64(s, MAX_IMG_BYTES, 'picture')
    try:
        Image.MAX_IMAGE_PIXELS = MAX_PIXELS
        im = Image.open(io.BytesIO(raw))
        if im.format not in ('JPEG', 'PNG', 'WEBP', 'GIF'): raise ValueError('x')
        if im.size[0] * im.size[1] > MAX_PIXELS: raise ValueError('x')
        im.load()
        return shrink(im)
    except Exception: raise ValueError('I could not read that picture. Use a JPEG, PNG or WebP.')


def pdf(d):
    """One PDF -> (text, [pictures]). Text when there is some; pictures only when it is a scan."""
    raw = _b64(d.get('data') if isinstance(d, dict) else None, MAX_PDF_BYTES, 'PDF')
    if not raw.lstrip()[:5] == b'%PDF-': raise ValueError('That file is not a PDF.')
    try: import pypdf
    except ImportError: raise ValueError('Reading PDFs is not available on the server yet.')
    try:
        rd = pypdf.PdfReader(io.BytesIO(raw))
        if rd.is_encrypted: raise ValueError('This PDF is locked with a password. Open it, then attach a copy without the lock.')
        pages = rd.pages[:PDF_PAGES]
        text = '\n'.join((p.extract_text() or '') for p in pages)
        if len(re.sub(r'\s', '', text)) >= MIN_TEXT: return text, []
        pics = []
        for p in pages[:SCAN_IMGS]:
            for f in list(p.images)[:1]:
                try: pics.append(shrink(f.image))
                except Exception: pass
        if not pics: raise ValueError('This PDF has no text I can read. Attach photos or screenshots of its pages instead.')
        return '', pics
    except ValueError: raise
    except Exception: raise ValueError('I could not read that PDF.')


def process(pdfs, images):
    """The page's pdfs and images lists -> (docs, pics). Plain-words ValueError when something is wrong."""
    pdfs = [] if pdfs is None else pdfs; images = [] if images is None else images
    if not isinstance(pdfs, list) or not isinstance(images, list): raise ValueError('The attachments were not understood.')
    if len(pdfs) > MAX_PDFS: raise ValueError('You can attach %d PDF at a time.' % MAX_PDFS)
    if len(images) > MAX_IMAGES: raise ValueError('You can attach up to %d pictures at a time.' % MAX_IMAGES)
    pics = [image(d) for d in images]; docs = []
    for d in pdfs:
        text, more = pdf(d)
        name = d.get('name') if isinstance(d, dict) else ''
        if text: docs.append({'name': name or 'file.pdf', 'kind': 'pdf', 'text': text})
        pics += more
    return docs, pics[:MAX_IMAGES]
