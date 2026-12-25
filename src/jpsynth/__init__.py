"""日本の個人情報を模した合成データ生成器。実データは一切使わない。"""

from .people import PeopleConfig, generate_people

__all__ = ["SynthConfig", "generate", "write_csv", "PeopleConfig", "generate_people"]


def __getattr__(name: str):
    # generator は Faker を使う。people だけを使う場面（ブラウザー版など）で要らないように、使うときに読み込む
    if name in ("SynthConfig", "generate", "write_csv"):
        from . import generator
        return getattr(generator, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
