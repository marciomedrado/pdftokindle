import os
import re
import json
import fitz  # PyMuPDF
import base64
from io import BytesIO
from PIL import Image
from ebooklib import epub
from datetime import datetime


class PDFExtractor:
    """Extrai conteúdo estruturado de arquivos PDF."""

    def __init__(self, pdf_path):
        self.pdf_path = pdf_path
        self.doc = fitz.open(pdf_path)
        self.page_count = len(self.doc)

    def extract_all(self):
        """Extrai todo o conteúdo do PDF de forma estruturada."""
        pages = []
        for page_num in range(self.page_count):
            page_data = self.extract_page(page_num)
            pages.append(page_data)
        return {
            'title': self._detect_title(),
            'author': self._detect_author(),
            'page_count': self.page_count,
            'pages': pages
        }

    def extract_page(self, page_num):
        """Extrai conteúdo de uma página específica."""
        page = self.doc[page_num]
        blocks = page.get_text("dict", flags=fitz.TEXTFLAGS_TEXT)["blocks"]

        elements = []
        images = []

        for block in blocks:
            if block["type"] == 0:  # Text block
                for line in block.get("lines", []):
                    text = ""
                    max_font_size = 0
                    is_bold = False

                    for span in line.get("spans", []):
                        text += span["text"]
                        font_size = span.get("size", 12)
                        if font_size > max_font_size:
                            max_font_size = font_size
                        flags = span.get("flags", 0)
                        if flags & 2 ** 4:  # Bold
                            is_bold = True

                    text = text.strip()
                    if not text:
                        continue

                    element_type = self._classify_text(text, max_font_size, is_bold)
                    elements.append({
                        'type': element_type,
                        'content': text,
                        'font_size': max_font_size,
                        'is_bold': is_bold
                    })

            elif block["type"] == 1:  # Image block
                try:
                    img_data = self._extract_image(page, block)
                    if img_data:
                        images.append(img_data)
                        elements.append({
                            'type': 'image',
                            'image_index': len(images) - 1,
                            'alt_text': f'Imagem da página {page_num + 1}',
                            'description': ''
                        })
                except Exception:
                    pass

        return {
            'page_num': page_num + 1,
            'elements': elements,
            'images': images
        }

    def _classify_text(self, text, font_size, is_bold):
        """Classifica o tipo de elemento com base no tamanho da fonte e estilo."""
        if font_size >= 20 and is_bold:
            return 'h1'
        elif font_size >= 16 and is_bold:
            return 'h2'
        elif font_size >= 14 and is_bold:
            return 'h3'
        elif is_bold and len(text) < 100:
            return 'h3'
        elif text.startswith(('•', '-', '–', '◦', '▪')):
            return 'list_item'
        elif re.match(r'^\d+[\.\)]\s', text):
            return 'ordered_list_item'
        else:
            return 'paragraph'

    def _extract_image(self, page, block):
        """Extrai uma imagem do bloco."""
        try:
            xref = block.get("image", None)
            if xref:
                base_image = self.doc.extract_image(xref)
                if base_image:
                    img_bytes = base_image["image"]
                    img_ext = base_image["ext"]
                    img = Image.open(BytesIO(img_bytes))
                    if img.width < 50 or img.height < 50:
                        return None

                    buffer = BytesIO()
                    img.save(buffer, format='PNG')
                    img_base64 = base64.b64encode(buffer.getvalue()).decode('utf-8')

                    return {
                        'data': img_base64,
                        'ext': 'png',
                        'width': img.width,
                        'height': img.height,
                        'alt_text': '',
                        'description': ''
                    }
        except Exception:
            pass

        # Fallback: try page images
        try:
            image_list = page.get_images(full=True)
            for img_info in image_list:
                xref = img_info[0]
                base_image = self.doc.extract_image(xref)
                if base_image:
                    img_bytes = base_image["image"]
                    img = Image.open(BytesIO(img_bytes))
                    if img.width < 50 or img.height < 50:
                        continue

                    buffer = BytesIO()
                    img.save(buffer, format='PNG')
                    img_base64 = base64.b64encode(buffer.getvalue()).decode('utf-8')

                    return {
                        'data': img_base64,
                        'ext': 'png',
                        'width': img.width,
                        'height': img.height,
                        'alt_text': '',
                        'description': ''
                    }
        except Exception:
            pass

        return None

    def _detect_title(self):
        """Tenta detectar o título do documento."""
        metadata = self.doc.metadata
        if metadata and metadata.get('title'):
            return metadata['title']

        # Try first page
        if self.page_count > 0:
            page = self.doc[0]
            blocks = page.get_text("dict", flags=fitz.TEXTFLAGS_TEXT)["blocks"]
            max_size = 0
            title_text = ""
            for block in blocks:
                if block["type"] == 0:
                    for line in block.get("lines", []):
                        for span in line.get("spans", []):
                            if span.get("size", 0) > max_size:
                                max_size = span["size"]
                                title_text = span["text"].strip()
            if title_text:
                return title_text

        return "Documento sem título"

    def _detect_author(self):
        """Tenta detectar o autor do documento."""
        metadata = self.doc.metadata
        if metadata and metadata.get('author'):
            return metadata['author']
        return "Autor desconhecido"

    def close(self):
        self.doc.close()


class EPUBGenerator:
    """Gera EPUB 3.0 acessível a partir dos dados extraídos."""

    def __init__(self, data, output_path):
        self.data = data
        self.output_path = output_path
        self.book = epub.EpubBook()

    def generate(self):
        """Gera o arquivo EPUB."""
        self._setup_metadata()
        self._create_stylesheet()
        chapters = self._create_chapters()
        self._create_navigation(chapters)
        self._write()
        return self.output_path

    def _setup_metadata(self):
        """Configura metadados do EPUB."""
        title = self.data.get('title', 'Documento Convertido')
        author = self.data.get('author', 'Autor Desconhecido')

        self.book.set_identifier(f'pdftokindle-{datetime.now().strftime("%Y%m%d%H%M%S")}')
        self.book.set_title(title)
        self.book.set_language('pt-BR')
        self.book.add_author(author)

        # EPUB 3.0 metadata
        self.book.add_metadata('DC', 'description', f'Conversão acessível de: {title}')
        self.book.add_metadata(None, 'meta', '', {
            'property': 'dcterms:modified',
            'content': datetime.now().strftime('%Y-%m-%dT%H:%M:%SZ')
        })
        # Accessibility metadata
        self.book.add_metadata(None, 'meta', 'textual', {
            'property': 'schema:accessMode'
        })
        self.book.add_metadata(None, 'meta', 'visual', {
            'property': 'schema:accessMode'
        })
        self.book.add_metadata(None, 'meta', 'textual', {
            'property': 'schema:accessModeSufficient'
        })
        self.book.add_metadata(None, 'meta', 'Reflowable text with semantic structure and image descriptions.', {
            'property': 'schema:accessibilitySummary'
        })

    def _create_stylesheet(self):
        """Cria stylesheet acessível para o EPUB."""
        css_content = '''
        @charset "UTF-8";
        body {
            font-family: Georgia, "Times New Roman", serif;
            line-height: 1.6;
            margin: 1em;
            padding: 0;
            color: #1a1a1a;
        }
        h1 {
            font-size: 1.8em;
            margin-top: 1.5em;
            margin-bottom: 0.5em;
            color: #2c3e50;
            border-bottom: 2px solid #3498db;
            padding-bottom: 0.3em;
            page-break-before: always;
        }
        h2 {
            font-size: 1.4em;
            margin-top: 1.2em;
            margin-bottom: 0.4em;
            color: #34495e;
        }
        h3 {
            font-size: 1.2em;
            margin-top: 1em;
            margin-bottom: 0.3em;
            color: #7f8c8d;
        }
        p {
            margin: 0.5em 0;
            text-align: justify;
            text-indent: 1.5em;
        }
        p.first-paragraph {
            text-indent: 0;
        }
        ul, ol {
            margin: 0.5em 0 0.5em 1.5em;
            padding: 0;
        }
        li {
            margin: 0.3em 0;
        }
        img {
            max-width: 100%;
            height: auto;
            display: block;
            margin: 1em auto;
        }
        figure {
            margin: 1em 0;
            text-align: center;
        }
        figcaption {
            font-style: italic;
            font-size: 0.9em;
            color: #666;
            margin-top: 0.5em;
        }
        .page-break {
            page-break-after: always;
        }
        '''
        self.style = epub.EpubItem(
            uid="style",
            file_name="style/default.css",
            media_type="text/css",
            content=css_content.encode('utf-8')
        )
        self.book.add_item(self.style)

    def _create_chapters(self):
        """Cria capítulos do EPUB a partir das páginas."""
        chapters = []
        current_chapter_content = []
        current_chapter_title = None
        chapter_count = 0
        image_count = 0
        pages = self.data.get('pages', [])

        for page in pages:
            for element in page.get('elements', []):
                el_type = element.get('type', 'paragraph')
                content = element.get('content', '')

                if el_type == 'h1':
                    # Save previous chapter
                    if current_chapter_content:
                        chapter = self._build_chapter(
                            chapter_count, current_chapter_title, current_chapter_content
                        )
                        chapters.append(chapter)
                        chapter_count += 1

                    current_chapter_title = content
                    current_chapter_content = [f'<h1>{self._escape_html(content)}</h1>']

                elif el_type == 'h2':
                    current_chapter_content.append(f'<h2>{self._escape_html(content)}</h2>')

                elif el_type == 'h3':
                    current_chapter_content.append(f'<h3>{self._escape_html(content)}</h3>')

                elif el_type == 'list_item':
                    cleaned = re.sub(r'^[•\-–◦▪]\s*', '', content)
                    current_chapter_content.append(f'<ul><li>{self._escape_html(cleaned)}</li></ul>')

                elif el_type == 'ordered_list_item':
                    cleaned = re.sub(r'^\d+[\.\)]\s*', '', content)
                    current_chapter_content.append(f'<ol><li>{self._escape_html(cleaned)}</li></ol>')

                elif el_type == 'image':
                    img_idx = element.get('image_index', 0)
                    images = page.get('images', [])
                    if img_idx < len(images):
                        img_data = images[img_idx]
                        alt_text = element.get('alt_text', f'Imagem {image_count + 1}')
                        description = element.get('description', '')

                        img_filename = f'images/image_{image_count}.png'
                        img_content = base64.b64decode(img_data['data'])

                        img_item = epub.EpubItem(
                            uid=f'image_{image_count}',
                            file_name=img_filename,
                            media_type='image/png',
                            content=img_content
                        )
                        self.book.add_item(img_item)

                        figure_html = f'''<figure role="img" aria-label="{self._escape_html(alt_text)}">
                            <img src="{img_filename}" alt="{self._escape_html(alt_text)}" />
                            {f'<figcaption>{self._escape_html(description)}</figcaption>' if description else ''}
                        </figure>'''
                        current_chapter_content.append(figure_html)
                        image_count += 1

                else:  # paragraph
                    if content:
                        current_chapter_content.append(f'<p>{self._escape_html(content)}</p>')

        # Save last chapter
        if current_chapter_content:
            chapter = self._build_chapter(
                chapter_count, current_chapter_title, current_chapter_content
            )
            chapters.append(chapter)

        # If no chapters were created, create a single one
        if not chapters:
            all_text = []
            for page in pages:
                for element in page.get('elements', []):
                    content = element.get('content', '')
                    if content:
                        all_text.append(f'<p>{self._escape_html(content)}</p>')

            chapter = self._build_chapter(0, self.data.get('title', 'Documento'), all_text)
            chapters.append(chapter)

        return chapters

    def _build_chapter(self, index, title, content_list):
        """Constrói um capítulo EPUB."""
        if not title:
            title = f'Seção {index + 1}'

        chapter = epub.EpubHtml(
            title=title,
            file_name=f'chapter_{index}.xhtml',
            lang='pt-BR'
        )

        html_content = f'''<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE html>
<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops" xml:lang="pt-BR" lang="pt-BR">
<head>
    <meta charset="UTF-8" />
    <title>{self._escape_html(title)}</title>
    <link rel="stylesheet" type="text/css" href="style/default.css" />
</head>
<body epub:type="bodymatter">
    <section epub:type="chapter" role="doc-chapter" aria-label="{self._escape_html(title)}">
        {''.join(content_list)}
    </section>
</body>
</html>'''

        chapter.content = html_content.encode('utf-8')
        chapter.add_item(self.style)
        self.book.add_item(chapter)
        return chapter

    def _create_navigation(self, chapters):
        """Cria navegação do EPUB (TOC e spine)."""
        # Table of Contents
        self.book.toc = [(chapter, []) for chapter in chapters]

        # Navigation document
        self.book.add_item(epub.EpubNcx())
        self.book.add_item(epub.EpubNav())

        # Add navigation CSS
        nav_css = epub.EpubItem(
            uid="nav_style",
            file_name="style/nav.css",
            media_type="text/css",
            content=b'nav ol { list-style: none; } nav ol li { margin: 0.5em 0; }'
        )
        self.book.add_item(nav_css)

        # Spine
        self.book.spine = ['nav'] + chapters

    def _write(self):
        """Escreve o EPUB no disco."""
        os.makedirs(os.path.dirname(self.output_path), exist_ok=True)
        epub.write_epub(self.output_path, self.book, {})

    def _escape_html(self, text):
        """Escapa texto para uso em HTML."""
        if not text:
            return ''
        text = text.replace('&', '&amp;')
        text = text.replace('<', '&lt;')
        text = text.replace('>', '&gt;')
        text = text.replace('"', '&quot;')
        return text


def extract_pdf_for_preview(pdf_path):
    """Extrai conteúdo do PDF e retorna JSON para prévia editável."""
    extractor = PDFExtractor(pdf_path)
    try:
        data = extractor.extract_all()
        return data
    finally:
        extractor.close()


def generate_epub_from_data(data, output_path):
    """Gera EPUB a partir dos dados editados."""
    generator = EPUBGenerator(data, output_path)
    return generator.generate()
