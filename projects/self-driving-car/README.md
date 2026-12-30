# Self-driving car

**Wish:** "A virtual car that learns from simulated camera images to complete unfamiliar tracks." Simulation only.

**Start it:** once, in this folder:

```
py -3.14 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
```

Then double-click `main.pyw`. Choose a driver and a track number, or drive yourself with the arrow keys.

## What is done

| Stage | State |
|---|---|
| A. Simulator: physics, collisions, checkpoints, random tracks, replay | done |
| B. Camera, finding the road in the picture, a driver that uses only the picture | done |
| C. Learning task (Gymnasium) and a small neural network (PyTorch) | done, with short trainings only |
| D. Comparing on unseen tracks with several seeds and targets set before | later. The numbers below are no proof of learning |

## First numbers

20 tracks that no network learned on, one lap each. All drivers got the same tracks and the same start. Made on December 30, 2026, on the processor of one computer.

| Driver | Laps finished | Crashes | Meters off the middle | Seconds for a lap |
|---|---|---|---|---|
| Random | 0 of 20 | 20 | 0.48 before the crash | – |
| Scripted, knows the road | 20 of 20 | 0 | 0.15 | 29.0 |
| Picture and rules, nothing learned | 20 of 20 | 0 | 0.11 | 41.6 |
| Network, copied the scripted driver for 42 s, seeds 1, 2 and 3 | 20 of 20 each | 0 | 0.12 | 38.1, 38.2, 37.8 |
| Network, learned from points alone for 4 min, seed 1 | 10 of 20 | 10 | 2.19 | 26.2 |
| The same after a fault in the training was fixed, 3.5 min, seed 1 | 13 of 20 | 7 | 2.12 | 27.4 |

What this says, and what it does not:

- The targets were not written down before the exam, so this is a first look and not the exam of stage D.
- The copied network had a teacher that knows the road. It learned to drive slowly like its teacher.
- Learning from points alone was tried **twice**, once before and once after the repair, both with seed 1. It drives faster and cuts close to the edge, and a third to a half of its drives end in a crash. One run each does not show that the repair helped.
- Later repairs of 0.3.2: a crash on the finish line is no lap, and a jump along the road earns no point. The exam with the first three drivers and the last network was repeated and gave the same numbers. The networks were trained with the points as they were before, and were not trained again, because the time for training was used up.
- Every number for every track is in [first-exam.json](results/first-exam.json) and [second-exam.json](results/second-exam.json), and the logs are next to them. The networks are not in Git. The commands below make new ones.

## Train one yourself

```
.venv\Scripts\python -m pip install -r requirements-torch.txt --extra-index-url https://download.pytorch.org/whl/cpu
.venv\Scripts\python train.py imitate --minutes 0.7
.venv\Scripts\python evaluate.py runs\imitate-1-…
```

A training stops by itself after the minutes you give. All trainings of 24 hours together get ten. Then press “Load a network…” in the window and choose `net.pt` in its folder. The network learns only in this simulation, and only from the small gray picture and the car's own speed.

## How it is made

- `sim.py` is the world. It draws nothing. Time goes in steps of 1/60 second, so a slow screen changes nothing, and the same seed and controls always give the same drive.
- `camera.py` draws the small picture that the car sees, and reads the road back out of it. `drivers.py` holds the drivers.
- `env.py` is the learning task. Only new meters in the right order that the car really drove earn points. A crash, standing still and jerky steering cost points. `policy.py` is the network, `train.py` trains it and `evaluate.py` is the exam.
- A driver that uses the picture gets the picture and its own speed, and nothing else. A test makes sure of it.
- **Limits:** flat ground, one car, no traffic, no shadows. The picture is much simpler than a real one, so nothing here says anything about real roads.
- **Tests:** `.venv\Scripts\python -m unittest tests.test_sim tests.test_camera tests.test_window tests.test_learning`. Result: [test report](TEST_REPORT.md).

## Where it comes from

Project 25 of [awesome-python-project-ideas](https://github.com/Ritesh-456/awesome-python-project-ideas) gave the idea. Codex wrote the specification, and Claude Code built from it in a development session. **It is not a build that Forge ran.** No code was copied.
