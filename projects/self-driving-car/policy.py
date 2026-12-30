"""A small neural network that looks at the picture and drives. It learns only in this simulation."""

import numpy as np
import torch
from torch import nn

from drivers import Sight
from env import FAST
from camera import small
from sim import Controls


class Net(nn.Module):
    def __init__(self):
        super().__init__()
        self.eyes = nn.Sequential(nn.Conv2d(1, 12, 5, stride=2, padding=2), nn.ReLU(), nn.Conv2d(12, 24, 3, stride=2, padding=1), nn.ReLU(), nn.Flatten())
        self.mind = nn.Sequential(nn.Linear(24 * 4 * 8 + 1, 96), nn.ReLU())
        self.hands, self.worth = nn.Linear(96, 2), nn.Linear(96, 1)
        self.spread = nn.Parameter(torch.full((2,), -0.7))
        nn.init.orthogonal_(self.hands.weight, 0.01)
        nn.init.zeros_(self.hands.bias)

    def forward(self, picture, speed):
        picture = picture.float().unsqueeze(1) / 127.5 - 1
        picture = picture - picture.mean((2, 3), keepdim=True)  # the light of the day does not matter
        x = self.mind(torch.cat([self.eyes(picture), speed], 1))
        return torch.tanh(self.hands(x)), self.worth(x).squeeze(1)


class Neural:
    """The network as a driver. It gets a Sight, like every camera driver."""

    def __init__(self, net):
        self.net = net.eval()

    @torch.no_grad()
    def drive(self, sight: Sight):
        action, _ = self.net(torch.from_numpy(small(sight.picture))[None], torch.tensor([[sight.speed / FAST]], dtype=torch.float32))
        steer, pedal = (float(v) for v in action[0])
        return Controls(steer, max(0.0, pedal), max(0.0, -pedal))


def save(net, path, about):
    torch.save({"net": net.state_dict(), "about": about}, path)


def load(path):
    kept = torch.load(path, map_location="cpu", weights_only=True)  # numbers only, never code
    net = Net()
    net.load_state_dict(kept["net"])
    return net, kept["about"]


def batch(seen):
    return torch.from_numpy(np.stack([s["picture"] for s in seen])), torch.from_numpy(np.stack([s["speed"] for s in seen]))
