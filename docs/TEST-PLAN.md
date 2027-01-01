# Testing the open questions

One New Game, one save, one restart.  Everything marked **Open** in [QUESTIONS.md](QUESTIONS.md) and
[CAPABILITIES.md](CAPABILITIES.md) is in one of the lists below, or in "Not in this session" with the reason.

## Set-up (built before the session)

| Piece | What it is for |
|---|---|
| Map A, the yard | New Game starts here.  A tester character whose replies run the numbered tests.  Visited before the save |
| Map B, the neighbour | One square away on the world map.  **Not** visited before the save |
| Map C, the spare | Registered at New Game as an empty placeholder, from a separate `.e1plus` patch.  Not visited before the save |
| Marks | A wall, a chest with known contents, a named place and a character with known skills on both A and B |

## Before the session: find the calls (no game restarts needed)

These have no known way yet.  Each is searched for in the program and the game's own scripts; what is found joins
part 1, and what is not stays Open with a note of where we looked.

- Sending the squad to another map from a conversation
- A countdown on the screen
- Moving the camera (cutscene)
- Bringing up the squad interface after Lua `RegisterSector`
- Opening the console, for `ChangeSector`
- The `Ladder` word in the map format

## Part 1: New Game, on map A

Tell the tester a number; write down yes, no, or what happened.

| # | Test | Answers |
|---|---|---|
| 1 | Arrive: a character says one line by itself, without a conversation | Thinking out loud on arrival |
| 2 | Read a paper item whose description holds a message | Information without dialogue |
| 3 | Blow charges against a building wall, then a tower | Destroying parts of the map |
| 4 | Walk down into a sunken passage with a roof | Underground places |
| 5 | Look past the map edge at scenery placed outside the walking area | The black void |
| 6 | Climb a ladder, if the format work finds how | Ladders |
| 7 | Shock a character and time it on the clock, with 30 and with 30000 | The unit of the shock number |
| 8 | A marksman against one target with a ghillie suit and one without | Camouflage and ghillie effect |
| 9 | Take the squad's weapons, then give them back | New capability |
| 10 | Wound a character by script without killing | New capability |
| 11 | Reinforcements arrive on a timer while fighting | New capability |
| 12 | Lock the exit, try to leave, unlock | New capability |
| 13 | A timer runs Lua that reads a file and registers one more map | Registering maps later |
| 14 | Run the calls found by the search above | One row each |

## The save

Stay on map A.  Before saving, have the tester: place a prop by script, kill one character, shock one, lay one
prone, make one squad hostile, and start a timer of five minutes.  Save to a free slot, then quit.

## Changes made while the game is closed

| Change | On |
|---|---|
| The text inside an existing step | script |
| A new reply in the tester's menu that runs a new step | script |
| Move one named place and add another | A and B |
| Move the wall and change a ground texture | A and B |
| Add a chest and change what an old one holds | A and B |
| Change the marked character's skills and model | A and B |
| Replace the spare's placeholder files with a real map | C |

## Part 2: load the save

| # | Test | Answers |
|---|---|---|
| 15 | Is what you placed, killed, shocked, posed and angered still so?  Does the timer still ring? | What survives saving |
| 16 | Old reply, then the new reply | Script changes without a New Game |
| 17 | On A: walk to both places, look at the wall, ground, chests and character | What a visited map takes |
| 18 | Go to B and check the same | What an unvisited map takes |
| 19 | Go to C | Spare maps as a way to avoid New Game |

## Not in this session

| Question | Why |
|---|---|
| A travel area larger than the original, smaller squares, no world map | Replaces the world map, which changes every other test.  A second New Game |
| A catalogue of the game's own objects and textures | Work on the files; needs one look in the level viewer, not a playthrough |
| Editing terrain and buildings by hand | A tool to write, not a game behaviour |

## Recording

One line per number: result, and a screenshot only when it looks wrong.  After the session each result goes into
QUESTIONS.md or CAPABILITIES.md as **[game]**, and anything unclear stays Open.
