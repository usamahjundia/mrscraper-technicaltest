import re
from datetime import datetime
from typing import Type, TypeVar

from bs4 import BeautifulSoup, Comment
from pydantic import BaseModel, create_model
from selectolax.parser import HTMLParser

# from scraper.tasks import SchemaColumn, TypeEnum
from scraper.tasks import TYPE_MAP, SchemaDescription


def clean_html(html: str) -> str:
    tree = HTMLParser(html)
    noise_selectors = [
        "script",
        "style",
        "noscript",
        "meta",
        "iframe",
        "svg",
        "nav",
        "footer",
        'asidelink[rel="stylesheet"]',
        'link[rel="icon"]',
        'link[rel="canonical"]',
        "base",
        # SEO and tracking
        "[data-google]",
        "[data-facebook]",
        "[data-twitter]",
        ".advertisement",
        ".ads",
        ".social-share",
        ".cookie-notice",
        # Common noise classes
        ".header",
        ".footer",  # Be selective here
    ]
    for selector in noise_selectors:
        for element in tree.css(selector):
            element.decompose()
    html = tree.html
    soup = BeautifulSoup(html, "lxml")
    for comment in soup.find_all(string=lambda x: isinstance(x, Comment)):
        comment.extract()
    semantic_attrs = {
        "id",
        "class",
        "name",
        "href",
        "src",
        "alt",
        "title",
        "role",
        "aria-label",
        "data-testid",
        "data-cy",
        "type",
        "value",
    }
    
    for tag in soup.find_all():
        tag.attrs = {k: v for k, v in tag.attrs.items() if k in semantic_attrs}
        if "class" in tag.attrs:
            classes = tag.attrs["class"]
            clean_classes = [
                c
                for c in classes
                if not re.match(r"^[a-z0-9_-]{15,}$", c)  # Remove hash-like
                and not c.startswith(("css-", "sc-", "jsx-"))  # Remove CSS-in-JS
                and len(c) > 2
            ]
            if clean_classes:
                tag.attrs["class"] = clean_classes
            else:
                del tag.attrs["class"]
        
    interactive_tags = {"input", "button", "select", "textarea", "img", "br", "hr"}
    for tag in soup.find_all():
        if (
            (not tag.get_text(strip=True))
            and (tag.name not in interactive_tags)
            and (not tag.find_all(interactive_tags))
        ):
            tag.decompose()

    # maybe prettied up html is a better idea
    html_content = str(soup)
    html_content = re.sub(r">\s+<", "><", html_content)

    # Clean up whitespace around self-closing tags
    html_content = re.sub(r"\s+/>", "/>", html_content)

    # Remove empty text nodes that are just whitespace
    html_content = re.sub(r">\s*\n\s*<", "><", html_content)
    
    return html_content

def schema_builder(schema_description: SchemaDescription) -> Type[BaseModel]:
    kwargs = dict()
    for property in schema_description.properties:
        datatype = TYPE_MAP[property.datatype]
        kwargs[property.key] = list[datatype] if property.is_list else datatype
    return create_model('DataSchema', **kwargs)