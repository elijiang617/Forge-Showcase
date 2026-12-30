<!-- Written by Codex (gpt-6.2-sol) on December 30, 2026, from the idea below. Nothing in it was changed. -->

**The idea it got:** "Make a dice game for two people at one computer. You throw one die as often as you like and collect the points, but a 1 loses everything from this turn. You can stop and keep your points. Whoever has 100 first wins. It should open in the browser without the internet."

# Pig for two players in one browser

## Goal

Build a two-player dice game that runs offline from a single HTML file. Players take turns rolling one die and banking points. The first player to bank at least 100 points wins.

## Scope

- Two people share one computer and take alternating turns. The active player can roll repeatedly or stop and bank the turn’s points.
- A roll of 1 clears the turn’s points and passes play to the other player. Previously banked points stay with the player.
- At 100 or more banked points, announce the winner and end play.
- Open the game directly from a local HTML file without internet access, a server, a build step or installed libraries. Support narrow phone screens and keyboard play.
- Default: Start a fresh game on opening, with Player 1 active and both players’ scores and the turn total at zero.
- Default: Use a fair six-sided die and add each roll of 2 through 6 to the current turn total.
- Default: Show both banked scores, the active player, the turn total and the latest roll. Explain the rules briefly on the page.
- Default: Provide Roll and Hold buttons. Holding banks the turn total, clears it and passes play unless the player wins.
- Default: Provide a New Game button that resets the game for another round.

## Exclusions

- None

## Assumptions

- Default: Opening the file starts a fresh game with Player 1 active and all totals at zero.
- Default: A single fair six-sided die produces values from 1 to 6. Rolls of 2 through 6 add their face value to the turn total.
- Default: The page shows both banked scores, whose turn it is, the turn total, the latest roll and brief rules.
- Default: Roll and Hold are the play controls. Holding ends the turn, and only banked points count toward winning. A score above 100 also wins.
- Default: New Game restores the initial state for a rematch.

## Proposals

- None

## Blocking questions

- None

## Acceptance checks

- The page defines exactly two human players who share one set of play controls.
- Opening the file initializes Player 1 as active with both banked scores and the turn total at zero.
- Each Roll action generates one uniformly distributed integer from 1 through 6.
- A roll of 2 through 6 adds its face value to the current turn total.
- After a roll of 2 through 6, the same player can roll again without a roll limit.
- A roll of 1 resets the turn total to zero without changing either banked score.
- A roll of 1 passes play to the other player.
- Hold adds the full turn total to the active player’s banked score.
- Hold clears the turn total after banking it.
- A Hold that leaves the player below 100 passes play to the other player.
- The first Hold that brings a player’s banked score to at least 100 declares that player the winner.
- Once a winner is declared, Roll and Hold cannot change the game state.
- The page identifies the active player during play and names the winner at game end.
- Both players’ banked scores are visible and update when points are banked.
- The displayed turn total tracks the current turn’s unbanked points.
- The page displays the result of the latest roll, including a 1 that ended a turn.
- Brief on-page instructions explain rolling, losing turn points on a 1, holding and winning.
- New Game restores the initial scores, turn, die display and enabled play controls and clears the winner.
- A single HTML file contains all markup, styles and scripts needed to play directly from a file URL, with no external dependencies or network requests.
- The viewport settings and responsive layout allow scores and controls to fit a narrow phone screen without horizontal scrolling.
- Roll, Hold and New Game are native buttons reachable by Tab and operable with Enter or Space.
- Keyboard focus is visibly indicated on each button.

## What the user asked for

- "Make a dice game for two people at one computer." (C1)
- "You throw one die" (C3)
- "as often as you like" (C5)
- "and collect the points" (C4)
- "but a 1 loses everything from this turn." (C6)
- "You can stop and keep your points." (C8)
- "Whoever has 100 first wins." (C11)
- "It should open in the browser without the internet." (C19)

## Claude prompt

Create a self-contained index.html for offline, two-player Pig. Use inline CSS and vanilla JavaScript. The user needs only a browser. The file must work when opened directly, with no server, build step, installed libraries or network requests. Limit edits to index.html. Leave FORGE.md and Reports untouched.

Start with Player 1 active, both banked scores and the turn total at zero, and no roll or winner displayed. Both people share Roll and Hold buttons. Roll one fair six-sided die per click. Show the result. On 2–6, add the face value to the turn total and let the same player roll again or hold. On 1, clear only the turn total and switch players. Keep the 1 visible so the next player can see why the turn ended.

Hold adds the turn total to the active player’s banked score and clears the turn total. If the new score is at least 100, name that player as winner and disable Roll and Hold. Otherwise switch players. New Game restores the initial state at any time.

Show both banked scores, the active player, the turn total, the latest roll and brief rules. Use a responsive layout that fits narrow phone screens without horizontal scrolling. Use native buttons with visible keyboard focus. Review the file against the acceptance checks, especially a 1 after several rolls, a winning Hold above 100 and a reset after victory.
