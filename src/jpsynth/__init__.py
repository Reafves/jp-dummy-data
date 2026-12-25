"""日本の個人情報を模した合成データ生成器。実データは一切使わない。"""

from .generator import SynthConfig, generate, write_csv
from .people import PeopleConfig, generate_people

__all__ = ["SynthConfig", "generate", "write_csv", "PeopleConfig", "generate_people"]
