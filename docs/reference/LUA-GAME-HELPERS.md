# Helpers the game wrote in Lua (275)

Functions defined in the files of Data/HardLife.zip, callable once `main.lua` has loaded their file.  Arguments are
the names the file gives them.  Not tried by us unless our notes say so.

| Function | Arguments |
| --- | --- |
| `ActionsWithBaseStore` | id, shopName, timeOut, petrolCount |
| `AddAmmoBoxes` | id, count |
| `AddBookMark` | id, book, bookID |
| `AddEmptyCan` | item |
| `AddGoldSlugs` | item |
| `AddIDForgery` | item |
| `AddOrDropItem` | item_name, condition |
| `AddRubberCuts` | item |
| `AddRubberPatches` | item |
| `AddWoodStick` | item |
| `AttachForegrip` | itemAttach, itemWeapon |
| `AttachStock` | itemAttach, itemWeapon |
| `buildItemLawType` | item |
| `CacheEmptyCanWeight` |  |
| `CalcFuelCanWeight` | item, weight |
| `CanAddForestock` | item |
| `CanAddRISForestock` | item |
| `CanChangeFoldStock` | item |
| `CanChangeStock` | item |
| `CanCraft` | item |
| `CanCutBarrel` | item |
| `CanDetachForegrip` | item |
| `CanDetachPistolTB` | item |
| `CanDrag` | item |
| `CanFoldBayonet` | item |
| `CanFoldBipod` | item |
| `CanForgeryID` | item |
| `CanModWeapon` | monster, use_item |
| `CanOpenCarShop` |  |
| `CanOpenFuelingDialog` |  |
| `CanUnpackBox` | item |
| `CanUseItem` | item |
| `Car:AddFuel` | value |
| `Car:AddUpgrade` | upgradeID |
| `Car:Car` | CarType |
| `Car:CheckNewTrouble` |  |
| `Car:Create` |  |
| `Car:DecFuel` | amount |
| `Car:GetFamilyID` |  |
| `Car:GetTitle` |  |
| `Car:GetUseFuel` |  |
| `Car:HasUpgrade` | upgradeID |
| `Car:Load` | Par |
| `Car:LoadInventory` | shop |
| `Car:Move` | pathLength, timeDelta |
| `Car:Remove` |  |
| `Car:RemoveFuel` | value |
| `Car:ResetTroubleProb` |  |
| `Car:Save` | Wri |
| `Car:SaveInventory` | shop |
| `Car:Say` | text |
| `Car:SetParams` | paramTable |
| `Car:TankSpace` |  |
| `Car:Update` |  |
| `Car:UpdateFuelLevel` |  |
| `Car:UpgradeAvailable` | upgradeID |
| `CarCondition` | car_id |
| `CarHasCriticalTrouble` | car_id |
| `CarHint` | mesh |
| `CarRepairManager:GetMechanicSkill` |  |
| `CarRepairManager:GetRealMechanicSkill` |  |
| `CarRepairManager:GetSkillBoost` | car |
| `CarRepairManager:IncreaseMechanicSkill` | value |
| `CarRepairManager:Open` | mechanicINI, skillLevel |
| `CarRepairManager:PrintCarState` | car |
| `CarRepairManager:PrintTroubles` | car |
| `CarRepairManager:SkillUp` | baseOffset, value |
| `CarRepairManager:TryFixSpecialTrouble` | car, trouble |
| `CarRepairManager:TryFixTrouble` | car, trouble |
| `CarRepairManager:TryToFixTrouble` | car, trouble |
| `CarRepairManager:UseBaloonItem` | itemName, trouble |
| `CarRepairManager:UseWaterItem` | itemName |
| `CarRepareAllTroubles` | car_id |
| `CarRepareCondition` | car_id |
| `CarSearchDialog` |  |
| `ChangeForestock` | item |
| `ChangeItem` | item |
| `ChangeItemByName` | id, itemName, newItem |
| `ChangeItemInHands` | id, newItem |
| `ChangeStock` | item |
| `ChangeTeamItemByName` | itemName, newItem |
| `ChangeWeaponsCondition` | id, minValue, maxValue, used |
| `CheckCar` | mesh |
| `CheckCompare` | itemPatch, itemReceiver |
| `CheckCompareAlcoholItems` | itemPatch, itemReceiver |
| `CheckCompareAnotherItems` | itemPatch, itemReceiver |
| `CheckFillWater` | mesh |
| `CheckGetPlank` |  |
| `CheckGetTwig` |  |
| `CheckItem` | mesh |
| `CheckMakeTensionWire` | itemOne, itemTwo |
| `CheckRefrig` | mesh |
| `CheckSafe` | mesh |
| `CheckSecretInToilette` | mesh |
| `CheckStolbAndWheel` | mesh |
| `CheckStorage` | mesh |
| `CheckTime` |  |
| `CheckTree` | mesh |
| `CheckUseKitchen` | mesh |
| `ClearHandsItemDirt` | id |
| `coefSorter` | a, b |
| `CrashGoldBig` | item |
| `CrashGoldRare` | item |
| `CrashGoldSmall` | item |
| `CutBarrel` | item |
| `CutMetalPlateHint` | monster |
| `cword` | n, w1, w2, w3 |
| `dbg` | obj, ident, path, list |
| `DelAddon` | addon_type |
| `DelBayonet` |  |
| `DelBipod` |  |
| `DelButt` |  |
| `DestroyItem` | item |
| `DetachForegrip` | item |
| `DetachPistolTB` | item |
| `DigAction` |  |
| `DoCar` | monster, mesh |
| `DoUseKitchen` | monster, mesh |
| `DropUsedItem` | item_name, condition |
| `FenceAction` |  |
| `FillCamouflageInfo` | item, show |
| `FillCanFromCar` | item |
| `FillCarFromCan` | item |
| `FillCarWithFuelFromItems` | items, fuelRemains |
| `FoldBayonet` | item |
| `FoldBipod` | item |
| `FuelCanContextMenu` | item |
| `FuelingDialog` |  |
| `GameDB:GetValue` | key, category |
| `GameDB:Init` |  |
| `GameDB:SetValue` | key, value, category |
| `generateSelectCarHandler` | veh |
| `GetAddon` | item, addon_type |
| `GetApple` | monster, mesh |
| `GetBanana` | monster |
| `GetBirstHitStart` | item |
| `GetBurstFireRate` | item |
| `GetCarSector` | car_id |
| `GetClipRounds` | item |
| `GetCoconut` | monster, mesh |
| `GetEffectiveRange` | item |
| `GetEvidenceStorage` |  |
| `GetItemAddonType` | item_name |
| `GetItemCoef` | item |
| `GetItemOwnerName` | item |
| `GetLawForItem` | item |
| `GetLawForItemName` | item_name |
| `GetLawStrForItem` | item |
| `GetMechanicSkill` | id |
| `GetMeshShop` | meshName |
| `GetMonsterUnusedItem` | monster, item_name |
| `GetNailsInBox` | box_item |
| `GetOrange` | monster, mesh |
| `GetPear` | monster, mesh |
| `GetPlank` | monster |
| `GetSaveRestrictor` |  |
| `GetSingleFireRate` | item |
| `GetSoldItemsDisappear` |  |
| `GetStdAddon` | item, addon_type |
| `GetStdPlug` | item, itemFamily |
| `GetTwig` | monster |
| `GetWeaponsToPoliceFromCar` |  |
| `GetWeaponsToRebelsFromCar` |  |
| `GetWeaponToPoliceFromHands` | id |
| `GetWeaponToRebelsFromHands` | id |
| `Handle_BoxThrowOut` | item |
| `Handle_BoxThrowOut_Menu` | item |
| `Handle_MakeBox` | item |
| `Handle_MakeBox_Menu` | item |
| `HasBayonet` |  |
| `HasBipod` |  |
| `HasButt` |  |
| `InRange` | n, nmin, nmax |
| `InSet` | n |
| `IsItemLegal` | item |
| `IsWeaponInHands` | id |
| `KitchenHint` | mesh |
| `Law.CheckCar` | permitLevel |
| `Law.CheckMonster` | monster, permitLevel |
| `Law.CheckMonsterByID` | localID, permitLevel |
| `Law.CheckTeam` | permitLevel, withCar |
| `loadLawData` |  |
| `loadMeshData` |  |
| `LoadTable` | tbl, Par |
| `MakeCarTrouble` | troubleID, troubleLevel, carID |
| `MineHint` | monster |
| `MovePlayerInactiveCars` | sector_name |
| `onBatteryChange` | itemBattery, itemReciever |
| `onBoxAdoptation` | itemExample, itemEmptyBox |
| `onItemDiscovery` | itemManual, itemRec |
| `onPhonePatch` | itemPayCard, itemPhone |
| `onSilencerAdoptation` | itemExample, itemEmptyBox |
| `OpenInput` |  |
| `OpenOutput` |  |
| `PalmHint` | monster |
| `RefuelAllCans` | cost |
| `RefuelCan` | cost |
| `RemoveBookMark` | item |
| `RemoveBookMarkByName` | id, book |
| `RemoveNailsFromBox` | box_item, count |
| `repairSilencer` | itemPatch, silencer |
| `SackAction` | item |
| `SafeHint` | monster, mesh_Name, key_ININame |
| `SaveTable` | tbl, Wri |
| `SecretInToiletteHint` | monster, mesh |
| `SectorActions:bindSafe` | id, shopName |
| `SectorActions:getCounter` | id |
| `SectorActions:getMeshFuel` | id |
| `SectorActions:getSafe` | id |
| `SectorActions:incCounter` | id, value |
| `SectorActions:reset` |  |
| `SectorActions:setCounter` | id, value |
| `SectorActions:setMeshFuel` | id, value |
| `SelectUsedUpgrade` | val |
| `SellPlayerShopItems` | shopName, sellCount |
| `SetCarAvailable` | car_id |
| `SetCarLegal` |  |
| `SetCarNotAvailable` | car_id |
| `SetCarToSector` | sector_name, car_id |
| `SetFullAdoptationForWeaponInHands` | id |
| `SetHandsItemOwnerName` | id |
| `SetItemOwner` |  |
| `SetMechanicSkill` | id, value |
| `SmartSkip` | time, timeNoBattle |
| `StolbAndWheelHint` | monster |
| `StorageHint` | monster, mesh_Name, key_ININame |
| `string:split` | inSplitPattern, outResults |
| `switch` | d |
| `TakeFood` | monster, mesh |
| `TreeHint` | monster |
| `Trouble:Load` | Par |
| `Trouble:Save` | Wri |
| `Trouble:Tick` | pathLength, timeDelta |
| `Trouble:Trouble` | troubleType |
| `TroubleManager:CreateTrouble` |  |
| `TroubleManager:GetType` | troubleTypeId |
| `TroubleManager:LoadTroubles` |  |
| `TryGetTreeFruit` | monster, mesh, best_fruit, good_fruit |
| `TryGetUralWheel` | monster, mesh |
| `TryToCutMetalPlate` | monster, mesh |
| `TryToMine` | monster, mesh |
| `TryToOpenSafe` | monster, mesh, safe_ININame, key_ININame, allow_explosive |
| `TryToOpenSecretToilette` | monster, mesh |
| `TryTouchPalm` | monster, mesh, fruit |
| `TryTouchStobAndWheel` | monster, mesh |
| `UnfoldItem` | item |
| `UnpackAmmoBox` | item |
| `UnpackMedBox` | item |
| `UnpackParamedicKit2` | item |
| `UnpackTushBox` | item |
| `UnpackUniformBox` | item |
| `UnpackUniformBundlePEPBox` | item |
| `UnpackUniformBundlePETBox` | item |
| `UnpackWeaponBox` | item |
| `UralWheelHint` | monster |
| `VehManager:AddCar` | carName, sector |
| `VehManager:BindCarToSector` | veh |
| `VehManager:CanLeaveCar` |  |
| `VehManager:CarDestroyed` |  |
| `VehManager:CheckKey` |  |
| `VehManager:GetCarByID` | CarID |
| `VehManager:HasCars` |  |
| `VehManager:KeyMenu` |  |
| `VehManager:LeaveCar` |  |
| `VehManager:Load` |  |
| `VehManager:LoadCarTypes` |  |
| `VehManager:Log` | text |
| `VehManager:Move` | pathLength, timeDelta |
| `VehManager:MoveItemsDialog` |  |
| `VehManager:OnSectorLoaded` |  |
| `VehManager:OnSectorUnload` |  |
| `VehManager:RemoveCar` | car |
| `VehManager:Save` |  |
| `VehManager:SelectCar` | car |
| `VehManager:UpdateGlobalIcons` |  |
