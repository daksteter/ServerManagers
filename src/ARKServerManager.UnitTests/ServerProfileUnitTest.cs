using Microsoft.VisualStudio.TestTools.UnitTesting;
using ServerManagerTool.Enums;
using ServerManagerTool.Lib;
using System.IO;
using System.Linq;

namespace ServerManagerTool.UnitTests
{
    /// <summary>
    /// The server's command line and the folders the app reads its saves from (checked against a live ASA server:
    /// docs\PORTING-PLAN.md, M1 and M5).
    /// </summary>
    [TestClass]
    public class ServerProfileUnitTest
    {
        private const string InstallDirectory = @"C:\ASA\Server1";

        [ClassInitialize]
        public static void ClassInitialize(TestContext _)
        {
            // no file watchers on the (nonexistent) install folder
            ServerProfile.EnableServerFilesWatcher = false;
        }

        private static ServerProfile NewProfile()
        {
            var profile = ServerProfile.FromDefaults();
            profile.InstallDirectory = InstallDirectory;
            profile.ServerMap = "TheIsland_WP";
            return profile;
        }

        #region Save folders

        [TestMethod]
        public void GetProfileSavePath_NoAlternateName_IsSavedArksMapFolder()
        {
            var path = ServerProfile.GetProfileSavePath(InstallDirectory, "", "TheIsland_WP");

            Assert.AreEqual(@"C:\ASA\Server1\ShooterGame\Saved\SavedArks\TheIsland_WP", path);
        }

        [TestMethod]
        public void GetProfileSavePath_AlternateName_ReplacesSavedArks()
        {
            // as the server lays it out: Saved\<alternate name>\<map>
            var path = ServerProfile.GetProfileSavePath(InstallDirectory, "AltTest", " TheIsland_WP ");

            Assert.AreEqual(@"C:\ASA\Server1\ShooterGame\Saved\AltTest\TheIsland_WP", path);
        }

        [TestMethod]
        public void GetProfileWorldSaveFile_IsMapNameDotArk()
        {
            var folder = ServerProfile.GetProfileSavePath(InstallDirectory, null, "Ragnarok_WP");

            Assert.AreEqual(Path.Combine(folder, "Ragnarok_WP.ark"), ServerProfile.GetProfileWorldSaveFile(folder, "Ragnarok_WP"));
        }

        #endregion

        #region Command line

        [TestMethod]
        public void GetServerArgs_StartsWithTheMapAndQuestionMarkOptions()
        {
            var profile = NewProfile();
            profile.QueryPort = 27016;

            var args = profile.GetServerArgs();

            Assert.StartsWith("TheIsland_WP?listen?QueryPort=27016?", args);
            // the ? options are one argument: no space before the first dash option
            Assert.IsLessThan(args.IndexOf(" -"), args.LastIndexOf('?'));
        }

        [TestMethod]
        public void GetServerArgs_PortAndPlayerLimit_AreDashOptions()
        {
            var profile = NewProfile();
            profile.ServerPort = 7779;
            profile.MaxPlayers = 20;

            var args = profile.GetServerArgs();

            // ASA ignores ?Port= and ?MaxPlayers=
            Assert.Contains(" -port=7779", args);
            Assert.Contains(" -WinLiveMaxPlayers=20", args);
            Assert.DoesNotContain("?Port=", args);
            Assert.DoesNotContain("?MaxPlayers=", args);
        }

        [TestMethod]
        [DataRow(false, false, false, false)]
        [DataRow(true, false, true, false)]
        [DataRow(true, true, true, true)]
        [DataRow(false, true, false, false)] // needs -usestore, so it's left out without it
        public void GetServerArgs_UseStoreAndBackupTransferPlayerDatas(bool useStore, bool backup, bool expectUseStore, bool expectBackup)
        {
            var profile = NewProfile();
            profile.UseStore = useStore;
            profile.BackupTransferPlayerDatas = backup;

            var args = profile.GetServerArgs();

            Assert.AreEqual(expectUseStore, args.Contains(" -usestore"));
            Assert.AreEqual(expectBackup, args.Contains(" -BackupTransferPlayerDatas"));
        }

        [TestMethod]
        public void GetServerArgs_ModIdsWithATestSuffix_PassedAsWritten()
        {
            var profile = NewProfile();
            profile.ServerModIds = "928988,931047-dev";
            profile.PassiveModIds = "12345-dev";

            var args = profile.GetServerArgs();

            // a mod developer's test build of an approved but unpublished mod
            Assert.Contains(" -mods=928988,931047-dev", args);
            Assert.Contains(" -passivemods=12345-dev", args);
        }

        [TestMethod]
        public void GetServerArgs_AdminPassword_IsNotOnTheCommandLine()
        {
            var profile = NewProfile();
            profile.AdminPassword = "Secret123";

            var args = profile.GetServerArgs();

            // it goes in GameUserSettings.ini
            Assert.DoesNotContain("ServerAdminPassword", args);
            Assert.DoesNotContain("Secret123", args);
        }

        [TestMethod]
        public void GetServerArgs_AlternateSaveName_IsPassedOnlyWhenSet()
        {
            var profile = NewProfile();
            Assert.DoesNotContain("AltSaveDirectoryName", profile.GetServerArgs());

            profile.AltSaveDirectoryName = "AltTest";
            Assert.Contains("?AltSaveDirectoryName=AltTest", profile.GetServerArgs());
        }

        [TestMethod]
        public void GetServerArgs_ExtraQuestionMarkArgs_FollowTheAppsOwnWithoutASpace()
        {
            var profile = NewProfile();
            profile.AdditionalArgs = "  ?SettingName=Value -OptionName";

            var args = profile.GetServerArgs();

            // joined to the app's ? options (one argument), before the app's dash options
            Assert.Contains("?SettingName=Value -OptionName -port=", args);
            Assert.DoesNotContain(" ?SettingName", args);
            Assert.IsLessThan(args.IndexOf(" -"), args.LastIndexOf('?'));
        }

        [TestMethod]
        public void GetServerArgs_ExtraDashArgs_AreSeparatedByASpace()
        {
            var profile = NewProfile();
            profile.AdditionalArgs = "-OptionName";

            var args = profile.GetServerArgs();

            // after the app's ? options, as its own argument
            Assert.Contains(" -OptionName -port=", args);
            Assert.AreEqual(args.IndexOf(" -OptionName"), args.IndexOf(" -"));
        }

        [TestMethod]
        public void GetServerArgs_ModIds_AreCommaSeparatedInLoadOrder()
        {
            var profile = NewProfile();
            profile.ServerModIds = "937184; 123 ,456";
            profile.PassiveModIds = "789 , 1011";

            var args = profile.GetServerArgs();

            Assert.Contains(" -mods=937184,123,456", args);
            Assert.Contains(" -passivemods=789,1011", args);
        }

        [TestMethod]
        public void GetServerArgs_NoMods_NoModsOption()
        {
            var profile = NewProfile();
            profile.ServerModIds = " ";
            profile.PassiveModIds = "";

            var args = profile.GetServerArgs();

            Assert.DoesNotContain("-mods=", args);
            Assert.DoesNotContain("-passivemods=", args);
        }

        [TestMethod]
        public void GetServerPlatformArg_ListsTheChosenPlatforms()
        {
            var profile = NewProfile();
            profile.ServerPlatformPC = true;
            profile.ServerPlatformXbox = true;
            profile.ServerPlatformPlayStation = false;
            profile.ServerPlatformMicrosoftStore = false;
            Assert.AreEqual("PC+XSX", profile.GetServerPlatformArg());
            Assert.Contains(" -ServerPlatform=PC+XSX", profile.GetServerArgs());

            profile.ServerPlatformPlayStation = true;
            profile.ServerPlatformMicrosoftStore = true;
            Assert.AreEqual("ALL", profile.GetServerPlatformArg());

            profile.ServerPlatformPC = profile.ServerPlatformXbox = profile.ServerPlatformPlayStation = profile.ServerPlatformMicrosoftStore = false;
            Assert.IsNull(profile.GetServerPlatformArg());
            Assert.DoesNotContain("-ServerPlatform", profile.GetServerArgs());
        }

        [TestMethod]
        public void GetServerArgs_EndsWithTheStandardOptions()
        {
            var args = NewProfile().GetServerArgs();

            Assert.Contains(" -nosteamclient -game -server", args);
        }

        [TestMethod]
        public void GetServerArgs_DisableHexagonSpending_IsTheDisableHexagonStoreLaunchOption()
        {
            var profile = NewProfile();
            Assert.DoesNotContain("-DisableHexagonStore", profile.GetServerArgs());

            profile.DisableHexagonSpending = true;
            Assert.Contains(" -DisableHexagonStore", profile.GetServerArgs());
        }

        [TestMethod]
        [DataRow(false, false, false, false)]
        [DataRow(true, false, true, false)]
        [DataRow(false, true, false, true)]
        [DataRow(true, true, false, true)] // -DisableDupeLogDeletes stops -ForceDupeLog from working
        public void GetServerArgs_DupeLogOptions_AreNeverPassedTogether(bool force, bool disableDeletes, bool forcePassed, bool disablePassed)
        {
            var profile = NewProfile();
            profile.ForceDupeLog = force;
            profile.DisableDupeLogDeletes = disableDeletes;

            var args = profile.GetServerArgs();

            Assert.AreEqual(forcePassed, args.Contains(" -ForceDupeLog"));
            Assert.AreEqual(disablePassed, args.Contains(" -DisableDupeLogDeletes"));
        }

        [TestMethod]
        public void LoadFromProfileFile_RemovedLaunchOptions_StillLoadsAndDoesNotPassThem()
        {
            // Disable VAC, Force DirectX 10, Force Shader Model 4 and Force low memory were removed: the ASA server
            // doesn't read -insecure, -d3d10, -sm4 or -lowmemory. A profile saved with them ticked still loads.
            var dir = NewTempDir();
            try
            {
                var file = Path.Combine(dir, "Old" + Config.Default.ProfileExtension);
                File.WriteAllText(file, """
                    {
                      "ProfileName": "Old profile",
                      "InstallDirectory": "C:\\ASA\\Server1",
                      "ServerMap": "TheIsland_WP",
                      "UseBattlEye": true,
                      "DisableValveAntiCheatSystem": true,
                      "ForceDirectX10": true,
                      "ForceShaderModel4": true,
                      "ForceLowMemory": true
                    }
                    """);

                var profile = ServerProfile.LoadFromProfileFileBasic(file, null);

                Assert.IsNotNull(profile);
                var args = profile.GetServerArgs();
                Assert.DoesNotContain("-NoBattlEye", args, "the profile's own settings were read");
                foreach (var option in new[] { " -insecure", " -d3d10", " -sm4", " -lowmemory" })
                    Assert.DoesNotContain(option, args);
            }
            finally
            {
                Directory.Delete(dir, true);
            }
        }

        #endregion

        #region Config files

        // Settings added in ASA v97 to v104.5 (docs\PORTING-PLAN.md, M7)
        private static readonly string[] NewSettingKeys =
        [
            "ElementalIslandShutdownFrequencyMultiplier", "ElementalIslandShutdownDurationMultiplier",
            "NumGachasPerTribeForPenalty", "GachasOverTribeLimitPenalty", "LimitReplicatorsPerSaddle",
            "LimitCloningChambersInTribeNum", "LimitCloningChambersInRangeNum", "LimitCloningChambersRange",
            "MaxActiveDTAttackOutposts", "MaxActiveDTDefendOutposts", "MaxActiveDTDragonNestOutposts",
            "MaxActiveDTTrenchDragonNestOutposts", "MaxActiveDTGoldIslands",
            // on the ARK wiki for ASA
            "UseCharacterTracker", "AutoRestartIntervalSeconds", "UpdateAllowedCheatersInterval", "CheatTeleportLocations",
        ];

        [TestMethod]
        public void SaveConfigFile_NewSettingsAtTheirDefaults_AreNotWritten()
        {
            var dir = NewTempDir();
            try
            {
                NewProfile().SaveConfigFile(dir);

                var ini = ReadIniFiles(dir);
                foreach (var key in NewSettingKeys)
                {
                    Assert.DoesNotContain(key + "=", ini, key);
                }
            }
            finally
            {
                Directory.Delete(dir, true);
            }
        }

        [TestMethod]
        public void SaveConfigFile_NewSettingsChanged_AreWrittenAndReadBack()
        {
            var dir = NewTempDir();
            var culture = System.Globalization.CultureInfo.CurrentCulture;
            try
            {
                // a culture whose minus sign isn't ASCII (like sv-SE): the server needs -1
                var minusCulture = (System.Globalization.CultureInfo)System.Globalization.CultureInfo.GetCultureInfo("en-US").Clone();
                minusCulture.NumberFormat.NegativeSign = "\u2212";
                System.Globalization.CultureInfo.CurrentCulture = minusCulture;

                var profile = NewProfile();
                profile.ElementalIslandShutdownFrequencyMultiplier = 0f;
                profile.ElementalIslandShutdownDurationMultiplier = 2f;
                profile.NumGachasPerTribeForPenalty = new(true, 150);
                profile.GachasOverTribeLimitPenalty = new(true, 2.5f);
                profile.LimitReplicatorsPerSaddle = new(true, 0);
                profile.LimitCloningChambersInTribeNum = new(true, -1);
                profile.LimitCloningChambersInRangeNum = new(true, 20);
                profile.LimitCloningChambersRange = new(true, 25000);
                profile.MaxActiveDTAttackOutposts = new(true, 1);
                profile.MaxActiveDTDefendOutposts = new(true, 2);
                profile.MaxActiveDTDragonNestOutposts = new(true, 3);
                profile.MaxActiveDTTrenchDragonNestOutposts = new(true, 0);
                profile.MaxActiveDTGoldIslands = new(true, 12);
                profile.SaveConfigFile(dir);

                var gameUserSettings = File.ReadAllText(Path.Combine(dir, "GameUserSettings.ini"));
                Assert.Contains("ElementalIslandShutdownFrequencyMultiplier=0.000000", gameUserSettings);
                Assert.Contains("ElementalIslandShutdownDurationMultiplier=2.000000", gameUserSettings);
                Assert.Contains("MaxActiveDTAttackOutposts=1", gameUserSettings);
                Assert.Contains("MaxActiveDTDefendOutposts=2", gameUserSettings);
                Assert.Contains("MaxActiveDTDragonNestOutposts=3", gameUserSettings);
                Assert.Contains("MaxActiveDTTrenchDragonNestOutposts=0", gameUserSettings);
                Assert.Contains("MaxActiveDTGoldIslands=12", gameUserSettings);

                var game = File.ReadAllText(Path.Combine(dir, "Game.ini"));
                Assert.Contains("NumGachasPerTribeForPenalty=150", game);
                Assert.Contains("GachasOverTribeLimitPenalty=2.500000", game);
                Assert.Contains("LimitReplicatorsPerSaddle=0", game);
                Assert.Contains("LimitCloningChambersInTribeNum=-1", game);
                Assert.Contains("LimitCloningChambersInRangeNum=20", game);
                Assert.Contains("LimitCloningChambersRange=25000", game);

                var loaded = ServerProfile.LoadFromConfigFiles(Path.Combine(dir, "Game.ini"), NewProfile());
                Assert.AreEqual(0f, loaded.ElementalIslandShutdownFrequencyMultiplier);
                Assert.AreEqual(2f, loaded.ElementalIslandShutdownDurationMultiplier);
                Assert.IsTrue(loaded.NumGachasPerTribeForPenalty.Equals(150));
                Assert.IsTrue(loaded.GachasOverTribeLimitPenalty.Equals(2.5f));
                Assert.IsTrue(loaded.LimitReplicatorsPerSaddle.Equals(0));
                Assert.IsTrue(loaded.LimitCloningChambersInTribeNum.Equals(-1));
                Assert.IsTrue(loaded.LimitCloningChambersInRangeNum.Equals(20));
                Assert.IsTrue(loaded.LimitCloningChambersRange.Equals(25000));
                Assert.IsTrue(loaded.MaxActiveDTAttackOutposts.Equals(1));
                Assert.IsTrue(loaded.MaxActiveDTDefendOutposts.Equals(2));
                Assert.IsTrue(loaded.MaxActiveDTDragonNestOutposts.Equals(3));
                Assert.IsTrue(loaded.MaxActiveDTTrenchDragonNestOutposts.Equals(0));
                Assert.IsTrue(loaded.MaxActiveDTGoldIslands.Equals(12));
            }
            finally
            {
                System.Globalization.CultureInfo.CurrentCulture = culture;
                Directory.Delete(dir, true);
            }
        }

        [TestMethod]
        public void SaveConfigFile_WikiListedSettingsChanged_AreWrittenAndReadBack()
        {
            var dir = NewTempDir();
            try
            {
                var profile = NewProfile();
                profile.UseCharacterTracker = true;
                profile.AutoRestartIntervalSeconds = new(true, 43200);
                profile.UpdateAllowedCheatersInterval = 120f;
                profile.SaveConfigFile(dir);

                var gameUserSettings = File.ReadAllText(Path.Combine(dir, "GameUserSettings.ini"));
                Assert.Contains("UseCharacterTracker=True", gameUserSettings);
                Assert.Contains("AutoRestartIntervalSeconds=43200", gameUserSettings);
                Assert.Contains("UpdateAllowedCheatersInterval=120.000000", gameUserSettings);

                var loaded = ServerProfile.LoadFromConfigFiles(Path.Combine(dir, "GameUserSettings.ini"), NewProfile());
                Assert.IsTrue(loaded.UseCharacterTracker);
                Assert.IsTrue(loaded.AutoRestartIntervalSeconds.Equals(43200));
                Assert.AreEqual(120f, loaded.UpdateAllowedCheatersInterval);

                // back to the defaults: the keys go away again
                loaded.ResetServerOptions();
                loaded.SaveConfigFile(dir);
                var ini = ReadIniFiles(dir);
                Assert.DoesNotContain("UseCharacterTracker=", ini);
                Assert.DoesNotContain("AutoRestartIntervalSeconds=", ini);
                Assert.DoesNotContain("UpdateAllowedCheatersInterval=", ini);
            }
            finally
            {
                Directory.Delete(dir, true);
            }
        }

        #endregion

        #region Cheat teleport locations

        [TestMethod]
        public void SaveConfigFile_CheatTeleportLocations_AreWrittenAsTheServerReadsThemAndReadBack()
        {
            var dir = NewTempDir();
            var culture = System.Globalization.CultureInfo.CurrentCulture;
            try
            {
                // decimal commas and a non-ASCII minus sign must not reach the file
                var commaCulture = (System.Globalization.CultureInfo)System.Globalization.CultureInfo.GetCultureInfo("de-DE").Clone();
                commaCulture.NumberFormat.NegativeSign = "\u2212";
                System.Globalization.CultureInfo.CurrentCulture = commaCulture;

                var profile = NewProfile();
                profile.CheatTeleportLocations.Add(new CheatTeleportLocation { TeleportName = "Hightower", X = 467967, Y = -359082, Z = 6879 });
                profile.CheatTeleportLocations.Add(new CheatTeleportLocation { TeleportName = "Cave, (north)", X = -260638.25, Y = 0, Z = -11202.5 });
                profile.CheatTeleportLocations.Add(new CheatTeleportLocation { TeleportName = "" });
                profile.CheatTeleportLocations.Add(new CheatTeleportLocation { TeleportName = "a\"b" });
                profile.SaveConfigFile(dir);

                var game = File.ReadAllText(Path.Combine(dir, "Game.ini"));
                Assert.Contains("CheatTeleportLocations=(TeleportName=\"Hightower\",TeleportLocation=(X=467967.0,Y=-359082.0,Z=6879.0))", game);
                Assert.Contains("CheatTeleportLocations=(TeleportName=\"Cave, (north)\",TeleportLocation=(X=-260638.25,Y=0.0,Z=-11202.5))", game);
                Assert.AreEqual(2, game.Split("CheatTeleportLocations=").Length - 1, "locations without a usable name aren't written");

                var loaded = ServerProfile.LoadFromConfigFiles(Path.Combine(dir, "Game.ini"), NewProfile()).CheatTeleportLocations;
                Assert.HasCount(2, loaded);
                Assert.IsTrue(loaded.IsEnabled);
                Assert.AreEqual("Cave, (north)", loaded[1].TeleportName);
                Assert.AreEqual(-260638.25, loaded[1].X);
                Assert.AreEqual(0, loaded[1].Y);
                Assert.AreEqual(-11202.5, loaded[1].Z);
                Assert.AreEqual("Y", loaded[1].ValidStatus);
            }
            finally
            {
                System.Globalization.CultureInfo.CurrentCulture = culture;
                Directory.Delete(dir, true);
            }
        }

        [TestMethod]
        public void SaveConfigFile_CheatTeleportLocationsCleared_AreRemovedFromTheFile()
        {
            var dir = NewTempDir();
            try
            {
                var profile = NewProfile();
                profile.CheatTeleportLocations.Add(new CheatTeleportLocation { TeleportName = "Base" });
                profile.SaveConfigFile(dir);
                Assert.Contains("CheatTeleportLocations=", ReadIniFiles(dir));

                profile.CheatTeleportLocations.Clear();
                profile.SaveConfigFile(dir);
                Assert.DoesNotContain("CheatTeleportLocations=", ReadIniFiles(dir));
            }
            finally
            {
                Directory.Delete(dir, true);
            }
        }

        [TestMethod]
        [DataRow("CheatTeleportLocations=(TeleportName=\"Hightower\",TeleportLocation=(X=467967.0,Y=-359082.0,Z=6879.0))", "Hightower", 467967.0, -359082.0, 6879.0)]
        [DataRow("CheatTeleportLocations=( TeleportLocation = ( Z=3 , Y=2, x=1 ), TeleportName = Base )", "Base", 1.0, 2.0, 3.0)]
        [DataRow("CheatTeleportLocations=(TeleportName=\"X=9\",TeleportLocation=(X=1.5,Z=-2))", "X=9", 1.5, 0.0, -2.0)]
        [DataRow("CheatTeleportLocations=nonsense", "", 0.0, 0.0, 0.0)]
        public void CheatTeleportLocation_FromIniValue(string line, string name, double x, double y, double z)
        {
            var location = ServerManagerTool.Common.Model.AggregateIniValue.FromINIValue<CheatTeleportLocation>(line);

            Assert.AreEqual(name, location.TeleportName);
            Assert.AreEqual(x, location.X);
            Assert.AreEqual(y, location.Y);
            Assert.AreEqual(z, location.Z);
        }

        [TestMethod]
        public void CheatTeleportLocations_AddFromText_TakesOnlyTheirLinesAndMarksDuplicateNames()
        {
            var locations = new CheatTeleportLocationList("CheatTeleportLocations");
            locations.AddFromText("[/script/shootergame.shootergamemode]\r\nbDisablePhotoMode=True\r\n"
                + "  CheatTeleportLocations=(TeleportName=\"Base\",TeleportLocation=(X=1.0,Y=2.0,Z=3.0))\n"
                + "CheatTeleportLocations=(TeleportName=\"Cave\",TeleportLocation=(X=4.0,Y=5.0,Z=6.0))");
            Assert.HasCount(2, locations);

            locations.AddFromText("CheatTeleportLocations=(TeleportName=\"BASE\",TeleportLocation=(X=7.0,Y=8.0,Z=9.0))");
            CollectionAssert.AreEqual(new[] { "W", "Y", "W" }, locations.Select(l => l.ValidStatus).ToArray());

            // the marks follow every change of a row
            locations[2].TeleportName = "Tower";
            CollectionAssert.AreEqual(new[] { "Y", "Y", "Y" }, locations.Select(l => l.ValidStatus).ToArray());
            locations[2].TeleportName = " ";
            Assert.AreEqual("N", locations[2].ValidStatus);

            locations.AddFromText(null);
            Assert.HasCount(3, locations);
            locations.Clear();
            Assert.IsFalse(locations.IsEnabled);
        }

        [TestMethod]
        public void SyncSettings_Administration_CopiesTheNewOptionsButNotTheTeleportLocations()
        {
            var source = NewProfile();
            source.UseCharacterTracker = true;
            source.ForceDupeLog = true;
            source.AutoRestartIntervalSeconds = new(true, 7200);
            source.UpdateAllowedCheatersInterval = 60f;
            source.CheatTeleportLocations.Add(new CheatTeleportLocation { TeleportName = "OtherMap" });

            var target = NewProfile();
            target.CheatTeleportLocations.Add(new CheatTeleportLocation { TeleportName = "Mine" });
            target.SyncSettings(ServerProfileCategory.Administration, source);

            Assert.IsTrue(target.UseCharacterTracker);
            Assert.IsTrue(target.ForceDupeLog);
            Assert.IsTrue(target.AutoRestartIntervalSeconds.Equals(7200));
            Assert.AreEqual(60f, target.UpdateAllowedCheatersInterval);
            Assert.HasCount(1, target.CheatTeleportLocations);
            Assert.AreEqual("Mine", target.CheatTeleportLocations[0].TeleportName);
        }

        #endregion

        #region Config file helpers

        private static string NewTempDir()
        {
            var dir = Path.Combine(Path.GetTempPath(), "AsmUnitTest_" + Path.GetRandomFileName());
            Directory.CreateDirectory(dir);
            return dir;
        }

        private static string ReadIniFiles(string dir)
        {
            var gameUserSettings = Path.Combine(dir, "GameUserSettings.ini");
            var game = Path.Combine(dir, "Game.ini");
            return (File.Exists(gameUserSettings) ? File.ReadAllText(gameUserSettings) : "")
                + (File.Exists(game) ? File.ReadAllText(game) : "");
        }

        #endregion

        #region New profiles

        [TestMethod]
        public void FromDefaults_NoOtherProfiles_StandardPorts()
        {
            var profile = ServerProfile.FromDefaults([]);

            Assert.AreEqual(7777, profile.ServerPort);
            Assert.AreEqual(27015, profile.QueryPort);
            Assert.AreEqual(32330, profile.RCONPort);
        }

        [TestMethod]
        public void FromDefaults_NextToAnotherProfile_NextPortsAndServerFolder()
        {
            var first = ServerProfile.FromDefaults();

            var second = ServerProfile.FromDefaults([first]);

            Assert.AreEqual(7778, second.ServerPort);
            Assert.AreEqual(27016, second.QueryPort);
            Assert.AreEqual(32331, second.RCONPort);
            // the first profile's folder isn't installed yet, so it doesn't exist: only the profile reserves it
            Assert.AreNotEqual(first.InstallDirectory, second.InstallDirectory, ignoreCase: true);
            Assert.AreEqual(Path.GetDirectoryName(first.InstallDirectory), Path.GetDirectoryName(second.InstallDirectory));
        }

        [TestMethod]
        public void FromDefaults_PortsUsedInAnyRole_AreSkipped()
        {
            var a = ServerProfile.FromDefaults();
            var b = ServerProfile.FromDefaults();
            // a: 7777 / 27015 / 32330; b takes the next game port as its query port and the next RCON port as its game port
            b.ServerPort = 32331;
            b.QueryPort = 7778;
            b.RCONPort = 32332;

            var profile = ServerProfile.FromDefaults([a, b, null]);

            Assert.AreEqual(7779, profile.ServerPort);
            Assert.AreEqual(27016, profile.QueryPort);
            Assert.AreEqual(32333, profile.RCONPort);
        }

        [TestMethod]
        public void FromDefaults_FreeDefaultPorts_AreKept()
        {
            var other = ServerProfile.FromDefaults();
            other.ServerPort = 7800;
            other.QueryPort = 27100;
            other.RCONPort = 32400;
            other.InstallDirectory = @"C:\ASA\Elsewhere";

            var profile = ServerProfile.FromDefaults([other]);

            Assert.AreEqual(7777, profile.ServerPort);
            Assert.AreEqual(27015, profile.QueryPort);
            Assert.AreEqual(32330, profile.RCONPort);
            Assert.AreEqual(ServerProfile.FromDefaults().InstallDirectory, profile.InstallDirectory);
        }

        #endregion
    }
}
