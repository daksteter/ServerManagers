using ServerManagerTool.Common.Model;
using ServerManagerTool.Common.Utils;
using System;
using System.Collections.Specialized;
using System.Globalization;
using System.Linq;
using System.Runtime.Serialization;
using System.Text.RegularExpressions;
using System.Windows;

namespace ServerManagerTool.Lib
{
    /// <summary>
    /// The CheatTeleportLocations lines of Game.ini: named places for the "cheat TP name" console command.
    /// </summary>
    [DataContract]
    public class CheatTeleportLocationList : AggregateIniValueList<CheatTeleportLocation>
    {
        public CheatTeleportLocationList(string aggregateValueName)
            : base(aggregateValueName, null)
        {
        }

        /// <summary>
        /// Adds the locations found in pasted text: a whole Game.ini or just its CheatTeleportLocations lines.
        /// </summary>
        public void AddFromText(string text)
        {
            var lines = (text ?? string.Empty)
                .Split('\r', '\n')
                .Select(l => l.Trim())
                .Where(l => l.StartsWith($"{IniCollectionKey}=", StringComparison.OrdinalIgnoreCase));

            foreach (var line in lines)
                Add(AggregateIniValue.FromINIValue<CheatTeleportLocation>(line));
        }

        // The list keeps the marks and IsEnabled (whether it's written) up to date by itself: rows are edited in a grid,
        // which doesn't report every edit.
        protected override void OnCollectionChanged(NotifyCollectionChangedEventArgs e)
        {
            if (e.OldItems != null)
            {
                foreach (CheatTeleportLocation location in e.OldItems)
                    location.Changed = null;
            }

            foreach (var location in this)
                location.Changed = Update;

            Update();
            base.OnCollectionChanged(e);
        }

        private void Update()
        {
            IsEnabled = this.Count > 0;

            foreach (var location in this)
            {
                var isDuplicate = this.Any(l => l != location && string.Equals(l.TeleportName?.Trim(), location.TeleportName?.Trim(), StringComparison.OrdinalIgnoreCase));
                location.ValidStatus = location.IsValid ? (isDuplicate ? "W" : "Y") : "N";
            }
        }
    }

    /// <summary>
    /// One location, written as (TeleportName="Name",TeleportLocation=(X=1.0,Y=2.0,Z=3.0)).
    /// </summary>
    [DataContract]
    public class CheatTeleportLocation : AggregateIniValue
    {
        private static readonly Regex NameRegex = new Regex(@"\bTeleportName\s*=\s*(?:""(?<name>[^""]*)""|(?<name>[^,()""]*))", RegexOptions.IgnoreCase);
        private static readonly Regex LocationRegex = new Regex(@"\bTeleportLocation\s*=\s*\((?<location>[^()]*)\)", RegexOptions.IgnoreCase);

        public static readonly DependencyProperty TeleportNameProperty = DependencyProperty.Register(nameof(TeleportName), typeof(string), typeof(CheatTeleportLocation), new PropertyMetadata(string.Empty, OnChanged));
        [DataMember]
        public string TeleportName
        {
            get { return (string)GetValue(TeleportNameProperty); }
            set { SetValue(TeleportNameProperty, value); }
        }

        public static readonly DependencyProperty XProperty = DependencyProperty.Register(nameof(X), typeof(double), typeof(CheatTeleportLocation), new PropertyMetadata(0.0, OnChanged));
        [DataMember]
        public double X
        {
            get { return (double)GetValue(XProperty); }
            set { SetValue(XProperty, value); }
        }

        public static readonly DependencyProperty YProperty = DependencyProperty.Register(nameof(Y), typeof(double), typeof(CheatTeleportLocation), new PropertyMetadata(0.0, OnChanged));
        [DataMember]
        public double Y
        {
            get { return (double)GetValue(YProperty); }
            set { SetValue(YProperty, value); }
        }

        public static readonly DependencyProperty ZProperty = DependencyProperty.Register(nameof(Z), typeof(double), typeof(CheatTeleportLocation), new PropertyMetadata(0.0, OnChanged));
        [DataMember]
        public double Z
        {
            get { return (double)GetValue(ZProperty); }
            set { SetValue(ZProperty, value); }
        }

        public static readonly DependencyProperty ValidStatusProperty = DependencyProperty.Register(nameof(ValidStatus), typeof(string), typeof(CheatTeleportLocation), new PropertyMetadata("N"));
        public string ValidStatus
        {
            get { return (string)GetValue(ValidStatusProperty); }
            set { SetValue(ValidStatusProperty, value); }
        }

        internal Action Changed;

        private static void OnChanged(DependencyObject d, DependencyPropertyChangedEventArgs e)
        {
            ((CheatTeleportLocation)d).Changed?.Invoke();
        }

        // a quote would end the name early in the INI value
        public bool IsValid => !string.IsNullOrWhiteSpace(TeleportName) && !TeleportName.Contains('"')
            && double.IsFinite(X) && double.IsFinite(Y) && double.IsFinite(Z);

        public override string GetSortKey()
        {
            return null;
        }

        public override bool IsEquivalent(AggregateIniValue other)
        {
            return false;
        }

        public override bool ShouldSave()
        {
            return IsValid;
        }

        public override void InitializeFromINIValue(string value)
        {
            if (string.IsNullOrWhiteSpace(value))
                return;

            // The base class splits at every comma, which breaks up the nested location (and a name with a comma).
            var name = NameRegex.Match(value);
            if (name.Success)
            {
                TeleportName = name.Groups["name"].Value.Trim();
                value = value.Remove(name.Index, name.Length);
            }

            var location = LocationRegex.Match(value);
            if (!location.Success)
                return;

            foreach (var pair in location.Groups["location"].Value.Split(DELIMITER))
            {
                var axis = pair.Split('=');
                if (axis.Length != 2 || !double.TryParse(axis[1].Trim(), NumberStyles.Float, CultureInfo.GetCultureInfo(StringUtils.DEFAULT_CULTURE_CODE), out var coordinate))
                    continue;

                switch (axis[0].Trim().ToUpperInvariant())
                {
                    case "X": X = coordinate; break;
                    case "Y": Y = coordinate; break;
                    case "Z": Z = coordinate; break;
                }
            }
        }

        public override string ToINIValue()
        {
            return $"(TeleportName=\"{TeleportName?.Trim()}\",TeleportLocation=(X={ToIni(X)},Y={ToIni(Y)},Z={ToIni(Z)}))";
        }

        private static string ToIni(double coordinate) => coordinate.ToString("0.0#####", CultureInfo.GetCultureInfo(StringUtils.DEFAULT_CULTURE_CODE));
    }
}
