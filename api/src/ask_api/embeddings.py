"""embeddings: text -> vector with a local ONNX model; `python -m ask_api.embeddings` downloads it."""

from dataclasses import dataclass
from pathlib import Path

from fastembed import TextEmbedding
from fastembed.common.model_description import ModelSource, PoolingType

E5_SMALL = 'intfloat/multilingual-e5-small'

# e5 needs them, other models get ('', '')
PREFIXES = {E5_SMALL: ('query: ', 'passage: ')}

# not built into FastEmbed; fp32 because the int8 file wants AVX512-VNNI and the server has AVX2 only
TextEmbedding.add_custom_model(
    model=E5_SMALL,
    pooling=PoolingType.MEAN,
    normalization=True,
    sources=ModelSource(hf=E5_SMALL),
    dim=384,
    model_file='onnx/model.onnx',
)


@dataclass(frozen=True)
class Encoder:
    model: TextEmbedding
    query_prefix: str
    passage_prefix: str

    @property
    def dim(self) -> int:
        return self.model.embedding_size

    def query(self, text: str) -> list[float]:
        return next(iter(self.model.embed([self.query_prefix + text]))).tolist()

    def passages(self, texts: list[str]) -> list[list[float]]:
        # FastEmbed's default batch of 256 needs more memory than the container has
        texts = [self.passage_prefix + t for t in texts]
        return [v.tolist() for v in self.model.embed(texts, batch_size=16)]


def load_encoder(name: str, cache: Path, download: bool = False) -> Encoder:
    # only `make model` downloads; the container is read-only
    model = TextEmbedding(name, cache_dir=str(cache), local_files_only=not download)
    query_prefix, passage_prefix = PREFIXES.get(name, ('', ''))
    return Encoder(model, query_prefix, passage_prefix)


if __name__ == '__main__':
    from ask_api.config import load_config

    config = load_config()
    try:
        encoder = load_encoder(config.embedding_model, config.models)
    except ValueError:
        # not in the cache yet; with download=True FastEmbed would ask Hugging Face every time
        encoder = load_encoder(config.embedding_model, config.models, download=True)
    print(f'{config.embedding_model}: {encoder.dim} dims in {config.models}')
