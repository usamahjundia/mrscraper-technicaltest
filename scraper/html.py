import copy
import hashlib
import re
from collections import defaultdict
from typing import Dict, List, Optional, Tuple

from bs4 import BeautifulSoup, Comment, NavigableString
