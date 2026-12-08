class Memory:
    def __init__(self, block_bytes: int) -> None:
        self.block_bytes = block_bytes
        self.words: dict[int, int] = {}

    def read(self, address: int) -> int:
        return self.words.get(address, 0)

    def block(self, base: int) -> list[int]:
        return [self.read(base + offset) for offset in range(0, self.block_bytes, 4)]

    def write_block(self, base: int, data: list[int]) -> None:
        if base % self.block_bytes or len(data) != self.block_bytes // 4:
            raise ValueError("dirección base o tamaño del bloque inválido")
        for word, value in enumerate(data):
            self.words[base + word * 4] = value
