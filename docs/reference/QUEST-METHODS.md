# Quest script object methods (109)

Methods called at least ten times in the game's quest scripts.  Unlike the built-ins, these are mostly written in
quest script and attached to objects, so a method works only on an object that has it, and you can write your own.
**Defined on** counts the objects whose definition we found.

| Method | Calls | Defined on | Mark | Example |
| --- | --- | --- | --- | --- |
| `Say` | 786 |  | ours, notes | `Say("...")` |
| `RegisterMe` | 624 |  | ours, notes | `RegisterMe("...")` |
| `SetSector` | 463 | 2 | ours, notes | `SetSector(Object[0])` |
| `HasItem` | 348 | 4 | shipped, notes | `HasItem("pistol_name")` |
| `DecMoney` | 287 |  | shipped, notes | `Object[601].DecMoney(50)` |
| `AddQuest` | 284 |  | ours | `AddQuest(Object^[803:Ter7Ammo], Object[0])` |
| `ChangePlayerReputation` | 242 |  | shipped | `MySector.ChangePlayerReputation(1)` |
| `CheckPrecedence` | 229 |  | shipped | `CheckPrecedence()` |
| `AddItem` | 224 | 1 | shipped, notes | `AddItem("...")` |
| `SEX` | 203 |  | shipped | `Object[601].SEX("...", "...")` |
| `GetMoney` | 198 |  | shipped, notes | `Object[601].GetMoney()` |
| `CompleteQuest` | 164 | 74 | shipped | `CompleteQuest()` |
| `DelItem` | 155 | 2 | shipped, notes | `DelItem("...")` |
| `ChangeProfessionalship` | 154 |  | shipped | `Object[601].ChangeProfessionalship(3)` |
| `FailQuest` | 130 | 75 | shipped | `FailQuest()` |
| `PrintExitUserChoice` | 126 | 48 | shipped | `PrintExitUserChoice()` |
| `GoalFailed` | 113 | 66 | shipped | `GoalFailed()` |
| `AddMoney` | 105 |  | ours, notes | `Object[601].AddMoney(100)` |
| `HasInTeam` | 104 |  | shipped | `Object[601].HasInTeam(this^)` |
| `BecomeHostile` | 101 | 1 | shipped, notes | `Object[5].BecomeHostile(Object[601])` |
| `TakeQuest` | 99 | 81 | ours | `TakeQuest()` |
| `MakeContract` | 87 |  | ours, notes | `ObjectRef[0].MakeContract(1)` |
| `AddFriend` | 85 |  | shipped | `AddFriend(Object[601])` |
| `Init` | 82 |  | shipped |  |
| `MainConv` | 82 |  | ours, notes | `MainConv()` |
| `GoalReached` | 79 | 66 | ours | `GoalReached()` |
| `BecomeEnemy` | 73 |  | ours, notes | `BecomeEnemy(Object[601])` |
| `Describe3` | 72 | 8 | shipped | `Object[605].Describe3()` |
| `SetOwner` | 71 |  | ours, notes | `SetOwner(2)` |
| `LoadMe` | 66 | 23 | ours, notes | `LoadMe(ObjectRef[0])` |
| `GetAttitude` | 63 |  | shipped | `GetAttitude(Object[601])` |
| `NumberOfItems` | 60 | 4 | shipped | `Object[601].NumberOfItems("dice")` |
| `RebuildAttitudes` | 52 |  | ours, notes | `RebuildAttitudes()` |
| `DelFromTeam` | 50 | 1 | shipped, notes | `Object[601].DelFromTeam(Object[645])` |
| `NeutralToAll` | 48 |  | shipped | `NeutralToAll()` |
| `BecomeNeutral` | 47 |  | ours, notes | `BecomeNeutral(Object[601])` |
| `SendSpecialPatrol` | 41 |  | shipped | `Object[4].SendSpecialPatrol(Object[558], Object[580], 1, 0)` |
| `CanAddTeamMember` | 41 |  | shipped | `Object[601].CanAddTeamMember()` |
| `OneMonthPrice` | 40 |  | shipped | `ObjectRef[0].OneMonthPrice()` |
| `GetDayPrice` | 40 |  | shipped | `ObjectRef[0].GetDayPrice()` |
| `AboutMyself` | 40 | 1 | shipped | `Object^[856:SayNow].AboutMyself(ObjectRef[0])` |
| `OneWeekPrice` | 40 |  | shipped | `ObjectRef[0].OneWeekPrice()` |
| `ShowPlace` | 38 |  | shipped | `MySector.ShowPlace("S_TVEnter")` |
| `ChangeReputation` | 33 |  | ours, notes | `Object[601].ChangeReputation(1)` |
| `KillMe` | 32 |  | ours, notes | `KillMe()` |
| `Show` | 32 |  | ours, notes | `Show()` |
| `ManageArmy` | 32 | 1 | shipped | `ObjectRef[0].ManageArmy(Object^[454:APlayerGuards])` |
| `WaitForPlayer` | 31 |  | shipped | `TmpSeller.WaitForPlayer()` |
| `AddEnemy` | 31 |  | shipped | `AddEnemy(ref(Object[601]))` |
| `AboutEquipment` | 30 | 1 | shipped | `Object^[856:SayNow].AboutEquipment(ObjectRef[0])` |
| `SimpleManageArmy` | 29 | 1 | shipped |  |
| `GetBoxName` | 28 | 1 | shipped | `Object^[23:GroundBox].GetBoxName(Object[564], "PLAYERSAFE", 0)` |
| `OccupyFiringPosition` | 28 | 1 | shipped | `ObjectRef[0].OccupyFiringPosition("S_TVExit")` |
| `Resurrect` | 27 | 1 | ours | `Resurrect()` |
| `AddToTeam` | 26 |  | shipped, notes | `Object[601].AddToTeam(Object[671])` |
| `GetNumberOfDefenders` | 26 |  | shipped | `GetNumberOfDefenders()` |
| `SetMaxCount` | 25 |  | shipped | `SetMaxCount()` |
| `DelAllItem` | 25 | 1 | shipped | `Object^[6:Team].DelAllItem("XXX3")` |
| `IsGameItem` | 25 | 1 | shipped | `Object^[9:Com].IsGameItem(local_str^[0])` |
| `ForceSetLocation` | 22 |  | shipped | `ForceSetLocation("RicoRies")` |
| `Hold` | 22 | 1 | shipped | `ObjectRef[0].Hold(3)` |
| `Process` | 22 | 1 | shipped, notes | `Object^[738:ItemsLaw].Process(Object[0], 1, 1)` |
| `GiveItem` | 22 |  | shipped | `Object[601].GiveItem("...", Object[692])` |
| `AddTradeSkill` | 21 | 1 | shipped | `AddTradeSkill(local_int^[0])` |
| `DelAllItems` | 21 | 1 | shipped | `Object^[33:Car].DelAllItems("...", 0)` |
| `ReadConfig` | 20 | 13 | shipped | `Object^[698:MainMine].ReadConfig(StringFlag^[75])` |
| `GetSize` | 20 |  | shipped | `GetSize()` |
| `DocsCollected` | 19 | 1 | shipped | `DocsCollected(Object[0], 0)` |
| `AddTied` | 19 | 1 | shipped | `Object[601].AddTied(Object[761])` |
| `GetID` | 19 | 1 | shipped | `Car.GetID()` |
| `Describe2` | 18 | 17 | shipped | `Describe2()` |
| `GetLevelFromShops` | 17 | 1 | shipped | `GetLevelFromShops(local_str^[0])` |
| `HasWeaponInHands` | 17 |  | shipped | `Object[601].HasWeaponInHands()` |
| `AddSquad` | 17 | 3 | shipped | `AddSquad(10)` |
| `DelTied` | 17 | 1 | shipped | `Object[601].DelTied(Object[761])` |
| `SetCount` | 17 |  | shipped | `Guards.SetCount(5)` |
| `DelAlwaysLoseSector` | 16 |  | shipped | `Object[4].DelAlwaysLoseSector(Object[559])` |
| `HasCriticalTrouble` | 15 | 1 | shipped | `Object^[33:Car].HasCriticalTrouble()` |
| `WearUniform` | 15 |  | shipped | `Object[601].WearUniform(1)` |
| `SetLocationInSector` | 14 |  | shipped | `Object[601].SetLocationInSector("entry")` |
| `DropItem` | 14 | 1 | shipped | `Object^[5:Man].DropItem(local_int^[4], local_str^[0])` |
| `UnloadMe` | 13 | 4 | ours | `UnloadMe()` |
| `GetSkill` | 13 | 1 | shipped, notes | `Object^[7:Mechanics].GetSkill(Object[601])` |
| `Unregister` | 13 |  | shipped | `Unregister()` |
| `HasRadio` | 13 | 1 | shipped | `Object^[6:Team].HasRadio()` |
| `Message` | 12 | 1 | shipped | `Message(Object[669], "...")` |
| `OnAttacked` | 12 | 6 | shipped | `super.OnAttacked()` |
| `OnKilled` | 11 | 9 | shipped | `super.OnKilled()` |
| `IsBail` | 11 | 1 | shipped | `ObjectRef[0].IsBail(Object[677])` |
| `BecomeFriend` | 11 |  | ours, notes | `BecomeFriend(Object[601])` |
| `ComeToMeCommand` | 11 | 1 | shipped | `GuardsType1.ComeToMeCommand(local_int^[2], 0)` |
| `CheckStart` | 11 | 3 | shipped | `CheckStart()` |
| `GetMonthlyPayment` | 11 |  | shipped | `Object[7].GetMonthlyPayment(1)` |
| `SetVisibilityCheck` | 10 | 1 | shipped | `SetVisibilityCheck(ObjectRef^[5])` |
| `SendPatrol` | 10 |  | shipped | `ObjectRef[0].SendPatrol(Object[574], Object[568], 10, 1)` |
| `DefineLocalAttitudes` | 10 | 1 | shipped | `DefineLocalAttitudes()` |
| `FullRepaire` | 10 | 1 | shipped | `Object^[33:Car].FullRepaire()` |
| `Fix` | 10 | 1 | shipped, notes | `Fix(Object[601])` |
| `GetRndWeapon` | 10 | 1 | shipped | `Object^[9:Com].GetRndWeapon(1)` |
| `GetRefById` | 10 | 1 | shipped | `Object^[6:Team].GetRefById(Flag^[28])` |
| `StrNumSpares` | 10 | 1 | shipped | `ObjectRef[0].StrNumSpares(local_int^[2])` |
| `HideMainConv` | 10 |  | shipped | `HideMainConv()` |
| `Enumerate` | 10 |  | shipped | `Guards.Enumerate()` |
| `Describe7` | 10 |  | shipped | `Object[672].Describe7()` |
| `IsNight` | 10 | 1 | shipped | `Object^[3:Counter].IsNight()` |
| `EatingAtBar` | 10 | 1 | shipped | `Object^[25:FoodModul].EatingAtBar()` |
| `RestoreMainConv` | 10 |  | shipped | `RestoreMainConv()` |
| `DelSquad` | 10 | 3 | shipped | `ObjectRef[0].DelSquad(Flag^[96])` |
| `GetBest` | 10 | 1 | shipped | `ObjectRef[0].GetBest(Object[601], local_str^[0], 0, 1)` |
