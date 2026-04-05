"""pytest共享fixtures"""

import sys
from pathlib import Path

# 将src目录添加到Python路径，以便导入模块
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root / "src"))
