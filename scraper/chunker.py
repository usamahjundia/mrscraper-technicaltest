from bs4 import BeautifulSoup, NavigableString, Tag
from typing import List, Dict, Tuple, Optional, Generator
from dataclasses import dataclass
from copy import deepcopy
import re


@dataclass
class ChunkInfo:
    """Information about a generated chunk"""

    content: str
    start_path: str
    end_path: str
    char_count: int
    element_count: int
    chunk_id: int


class HierarchyNode:
    """Represents a node in the hierarchy stack"""

    def __init__(self, tag: Tag, depth: int):
        self.tag_name = tag.name
        self.attributes = dict(tag.attrs) if tag.attrs else {}
        self.depth = depth
        self.original_tag = tag

    def create_opening_tag(self) -> str:
        """Generate opening tag string"""
        if not self.attributes:
            return f"<{self.tag_name}>"

        attr_str = " ".join([f'{k}="{v}"' for k, v in self.attributes.items()])
        return f"<{self.tag_name} {attr_str}>"

    def create_closing_tag(self) -> str:
        """Generate closing tag string"""
        return f"</{self.tag_name}>"


class ProgressiveHTMLChunker:
    """
    Progressively chunks HTML while preserving hierarchy for targeting.
    Processes DOM tree depth-first and creates chunks when size threshold is reached.
    """

    def __init__(
        self,
        max_chunk_size: int = 2000,
        min_chunk_size: int = 500,
        prefer_semantic_boundaries: bool = True,
        normalize_whitespace: bool = True,
        preserve_line_breaks: bool = False,
    ):
        self.max_chunk_size = max_chunk_size
        self.min_chunk_size = min_chunk_size
        self.prefer_semantic_boundaries = prefer_semantic_boundaries
        self.normalize_whitespace = normalize_whitespace
        self.preserve_line_breaks = preserve_line_breaks

        # Semantic elements that are good chunk boundaries
        self.semantic_boundaries = {
            "article",
            "section",
            "div",
            "header",
            "footer",
            "main",
            "aside",
            "nav",
            "figure",
            "blockquote",
            "p",
            "h1",
            "h2",
            "h3",
            "h4",
            "h5",
            "h6",
        }

        # Elements that should not be split
        self.atomic_elements = {
            "img",
            "input",
            "br",
            "hr",
            "meta",
            "link",
            "script",
            "style",
            "a",
        }

        # Elements where whitespace should be preserved
        self.preserve_whitespace_elements = {
            "pre",
            "code",
            "textarea",
            "script",
            "style",
            "samp",
            "kbd",
            "var",
        }

        # Elements that are purely structural (aggressive whitespace normalization)
        self.structural_elements = {
            "html",
            "body",
            "head",
            "div",
            "section",
            "article",
            "header",
            "footer",
            "main",
            "aside",
            "nav",
            "ul",
            "ol",
            "li",
            "table",
            "thead",
            "tbody",
            "tr",
            "td",
            "th",
        }

        # Current state
        self.hierarchy_stack: List[HierarchyNode] = []
        self.current_chunk_content: List[str] = []
        self.current_char_count: int = 0
        self.chunk_counter: int = 0
        self.chunks: List[ChunkInfo] = []

    def chunk_html(self, html_content: str) -> List[ChunkInfo]:
        """
        Main entry point for chunking HTML content.
        Returns list of chunks with preserved hierarchy.
        """
        soup = BeautifulSoup(html_content, "html.parser")

        # Optionally preprocess to clean up whitespace
        if self.normalize_whitespace:
            soup = self._preprocess_whitespace(soup)

        # Reset state
        self.hierarchy_stack = []
        self.current_chunk_content = []
        self.current_char_count = 0
        self.chunk_counter = 0
        self.chunks = []

        # Start processing from body or html
        root = soup.body if soup.body else soup.html if soup.html else soup
        if not root:
            return []

        # Begin traversal
        self._traverse_element(root)

        # Finalize last chunk if there's remaining content
        if self.current_chunk_content:
            self._finalize_current_chunk()

        return self.chunks

    def _traverse_element(self, element: Tag) -> None:
        """Recursively traverse DOM tree and build chunks"""
        if isinstance(element, NavigableString):
            self._process_text_node(element)
            return

        if not isinstance(element, Tag):
            return

        # Check if this is an atomic element
        if element.name in self.atomic_elements:
            self._process_atomic_element(element)
            return

        # Push current element to hierarchy stack
        hierarchy_node = HierarchyNode(element, len(self.hierarchy_stack))
        self.hierarchy_stack.append(hierarchy_node)

        # Add opening tag
        opening_tag = hierarchy_node.create_opening_tag()
        self._add_to_chunk(opening_tag)

        # Process children
        for child in element.children:
            if isinstance(child, NavigableString):
                self._process_text_node(child)
            elif isinstance(child, Tag):
                # Check if we should create chunk boundary before processing child
                if self._should_create_boundary_before(child):
                    if self.current_char_count >= self.min_chunk_size:
                        self._finalize_current_chunk()
                        self._start_new_chunk()

                self._traverse_element(child)

                # Check if we should create chunk boundary after processing child
                if self._should_create_boundary_after(child):
                    if self.current_char_count >= self.min_chunk_size:
                        self._finalize_current_chunk()
                        self._start_new_chunk()

        # Add closing tag
        closing_tag = hierarchy_node.create_closing_tag()
        self._add_to_chunk(closing_tag)

        # Pop from hierarchy stack
        self.hierarchy_stack.pop()

    def _process_text_node(self, text_node: NavigableString) -> None:
        """Process a text node with whitespace normalization"""
        if self._should_preserve_whitespace():
            text_content = str(text_node)
        else:
            text_content = self._normalize_text_content(str(text_node))

        if text_content:
            # Check if adding this text would exceed threshold
            if (
                self.current_char_count + len(text_content) > self.max_chunk_size
                and self.current_char_count >= self.min_chunk_size
            ):
                self._finalize_current_chunk()
                self._start_new_chunk()

            self._add_to_chunk(text_content)

    def _process_atomic_element(self, element: Tag) -> None:
        """Process an atomic element that shouldn't be split"""
        element_str = str(element)

        # Check if adding this element would exceed threshold
        if (
            self.current_char_count + len(element_str) > self.max_chunk_size
            and self.current_char_count >= self.min_chunk_size
        ):
            self._finalize_current_chunk()
            self._start_new_chunk()

        self._add_to_chunk(element_str)

    def _should_create_boundary_before(self, element: Tag) -> bool:
        """Determine if we should create a chunk boundary before this element"""
        if not self.prefer_semantic_boundaries:
            return False

        return (
            element.name in self.semantic_boundaries
            and self.current_char_count > self.min_chunk_size
        )

    def _should_create_boundary_after(self, element: Tag) -> bool:
        """Determine if we should create a chunk boundary after this element"""
        if not self.prefer_semantic_boundaries:
            return False

        return (
            element.name in self.semantic_boundaries
            and self.current_char_count > self.min_chunk_size
        )

    def _add_to_chunk(self, content: str) -> None:
        """Add content to current chunk"""
        self.current_chunk_content.append(content)
        self.current_char_count += len(content)

    def _finalize_current_chunk(self) -> None:
        """Finalize current chunk and add to chunks list"""
        if not self.current_chunk_content:
            return

        # Build complete HTML with hierarchy
        chunk_html = self._build_chunk_html()

        # Create chunk info
        chunk_info = ChunkInfo(
            content=chunk_html,
            start_path=self._get_current_path(),
            end_path=self._get_current_path(),
            char_count=self.current_char_count,
            element_count=len(
                [c for c in self.current_chunk_content if c.startswith("<")]
            ),
            chunk_id=self.chunk_counter,
        )

        self.chunks.append(chunk_info)
        self.chunk_counter += 1

    def _start_new_chunk(self) -> None:
        """Start a new chunk with current hierarchy context"""
        # Reset chunk state
        self.current_chunk_content = []
        self.current_char_count = 0

        # Re-open current hierarchy in new chunk
        for node in self.hierarchy_stack:
            opening_tag = node.create_opening_tag()
            self._add_to_chunk(opening_tag)

    def _build_chunk_html(self) -> str:
        """Build complete HTML for current chunk with proper hierarchy"""
        # Start with document structure
        html_parts = ["<!DOCTYPE html>", "<html>", "<head>", "</head>", "<body>"]

        # Add chunk content
        html_parts.extend(self.current_chunk_content)

        # Close any open hierarchy tags
        for node in reversed(self.hierarchy_stack):
            html_parts.append(node.create_closing_tag())

        # Close document structure
        html_parts.extend(["</body>", "</html>"])

        return "\n".join(html_parts)

    def _get_current_path(self) -> str:
        """Get CSS selector path for current position"""
        if not self.hierarchy_stack:
            return "body"

        path_parts = ["body"]
        for node in self.hierarchy_stack:
            selector = node.tag_name
            if "id" in node.attributes:
                selector += f"#{node.attributes['id']}"
            elif "class" in node.attributes:
                classes = node.attributes["class"]
                if isinstance(classes, list):
                    classes = " ".join(classes)
                selector += f".{classes.replace(' ', '.')}"
            path_parts.append(selector)

        return " > ".join(path_parts)

    def _preprocess_whitespace(self, soup: BeautifulSoup) -> BeautifulSoup:
        """Preprocess the entire document to clean up whitespace"""
        # Create a new soup with cleaned HTML
        cleaned_html = soup.prettify(formatter="minimal")
        return BeautifulSoup(cleaned_html, "html.parser")

    def _should_preserve_whitespace(self) -> bool:
        """Check if current context should preserve whitespace"""
        for node in self.hierarchy_stack:
            if node.tag_name in self.preserve_whitespace_elements:
                return True
        return False

    def _normalize_text_content(self, text: str) -> str:
        """Normalize text content based on context and settings"""
        if not self.normalize_whitespace:
            return text.strip()

        # Check if we're in a structural context (more aggressive normalization)
        in_structural_context = any(
            node.tag_name in self.structural_elements for node in self.hierarchy_stack
        )

        if in_structural_context:
            # Very aggressive whitespace normalization for structural elements
            normalized = re.sub(r"\s+", " ", text.strip())
            return normalized if normalized != " " else ""
        else:
            # Gentle normalization for content elements
            if self.preserve_line_breaks:
                # Preserve single line breaks, collapse multiple spaces
                normalized = re.sub(r"[ \t]+", " ", text)  # Collapse spaces/tabs
                normalized = re.sub(
                    r"\n{3,}", "\n\n", normalized
                )  # Max 2 consecutive newlines
                return normalized.strip()
            else:
                # Standard normalization: all whitespace becomes single space
                normalized = re.sub(r"\s+", " ", text.strip())
                return normalized if normalized != " " else ""

    def _clean_html_formatting(self, html_content: str) -> str:
        """Clean HTML formatting issues like excessive whitespace between tags"""
        # Remove whitespace between closing and opening tags
        html_content = re.sub(r">\s+<", "><", html_content)

        # Clean up whitespace around self-closing tags
        html_content = re.sub(r"\s+/>", "/>", html_content)

        # Remove empty text nodes that are just whitespace
        html_content = re.sub(r">\s*\n\s*<", "><", html_content)

        return html_content

    def get_chunk_summary(self) -> Dict:
        """Get summary statistics about the chunking process"""
        if not self.chunks:
            return {}

        char_counts = [chunk.char_count for chunk in self.chunks]
        return {
            "total_chunks": len(self.chunks),
            "avg_chunk_size": sum(char_counts) / len(char_counts),
            "min_chunk_size": min(char_counts),
            "max_chunk_size": max(char_counts),
            "total_characters": sum(char_counts),
        }

    def get_targeting_info(self) -> List[Dict]:
        """Get targeting information for each chunk"""
        return [
            {
                "chunk_id": chunk.chunk_id,
                "path": chunk.start_path,
                "char_count": chunk.char_count,
                "element_count": chunk.element_count,
            }
            for chunk in self.chunks
        ]
