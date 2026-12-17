from .galaxy import GalaxyWorld
from .gravity import GravityWorld
from .lightning import LightningWorld
from .magic_wand import MagicWorld
from .ripple import RippleWorld
from .world_manager import Transition, WorldManager

WORLD_CLASSES = [
    RippleWorld,
    LightningWorld,
    GalaxyWorld,
    MagicWorld,
    GravityWorld,
]

__all__ = [
    "WORLD_CLASSES",
    "GalaxyWorld",
    "GravityWorld",
    "LightningWorld",
    "MagicWorld",
    "RippleWorld",
    "Transition",
    "WorldManager",
]
