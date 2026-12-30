# Forge Showcase

Small programs, each from one sentence. Play them in the browser, download them for Windows, or read their source.

## [Visit Showcase](https://elijiang617.github.io/Forge-Showcase/)

| Page | What is there |
|---|---|
| [Gallery](https://elijiang617.github.io/Forge-Showcase/index.html) | Every program: what it does, strengths, limits, tests and downloads |
| [Compare](https://elijiang617.github.io/Forge-Showcase/compare.html) | The same kind of wish, built by Forge itself. What is missing is named |
| [Forge Progress](https://elijiang617.github.io/Forge-Showcase/progress.html) | What is built, released and tested, counted from Forge's own records |
| [Release History](https://elijiang617.github.io/Forge-Showcase/releases.html) | What each version of Forge brought |

**What is Forge?** A Windows app for people who want to build software with AI agents and stay in control. You describe a wish in your own words. Codex turns it into a plan, you approve it, Claude Code builds it, and Codex reviews the result. Forge is in development, its source is private, and it cannot be downloaded yet.

**Who made these programs?** The first twelve were made by Claude Code in a development session, from specifications by Codex. Forge did not build them. A program that Forge built says so on its page.

## The files

| Folder | Holds |
|---|---|
| `projects` | The source of each program, with its own README and tests |
| `site` | Data and styles of the pages |
| `downloads` | Source ZIPs. The Windows programs are in [Releases](https://github.com/elijiang617/Forge-Showcase/releases) |
| `tools` | Writes and checks the pages |

Write the pages yourself: `python tools/build_site.py`, then open `build/site/index.html`.

The Windows programs are not signed, so Windows may warn. Their check sums are on the page of each program. They contain software of others, listed in [THIRD-PARTY.md](THIRD-PARTY.md).

## License

| Part | License |
|---|---|
| The twelve example programs in `projects`, and their ZIPs | [MIT](projects/quiz-game/LICENSE). Use, change and share them, and keep the notice |
| The website: design, texts, data, screenshots, `site`, `pictures`, `tools` | All rights reserved |
| Forge's name, branding and code. The code is not here | All rights reserved |
| A folder in `projects` without a file `LICENSE` | All rights reserved |
| Software of others inside the programs | [Their own](THIRD-PARTY.md) |

The exact words are in [LICENSE](LICENSE).
