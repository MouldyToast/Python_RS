from api.parsers.jackson.codec.jackson_coord_grid_codec import JacksonCoordGridCodec
from api.parsers.jackson.object_mapper import Module


class JacksonCodecs(Module):
    def __init__(self):
        super().__init__()
        self.register_codec(JacksonCoordGridCodec())
