from dataclasses import dataclass


@dataclass
class GitItem:
    path: str
    x: str
    y: str

    @property
    def status(self) -> str:
        return f"{self.x}{self.y}"