#!/usr/bin/env python3
"""entinyGram (pluginless) -> UltraGram.

  ultragram_rebrand.py prepare <entinygram_dir>   before `cargo entiny setup`
  ultragram_rebrand.py apply   <entinygram_dir>   after it

Every edit is checked: if a target is missing the build stops instead of
silently shipping half-rebranded."""
import io, os, re, sys, zipfile
from pathlib import Path
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ultragram_logo as logo

PACKAGE = "hermes.messenger"
CHANNEL = "UItraGram"  # capital i on purpose: channel username only
ABI = "arm64-v8a"

mode, ROOT = sys.argv[1], Path(sys.argv[2]).resolve()
WT = ROOT / "worktree-pluginless"
MAIN = WT / "TMessagesProj/src/main"
JAVA = MAIN / "java/org/telegram"
RES = MAIN / "res"
FORK = ROOT / "src/fork"
SRES = ROOT / "src/res"


def read(p):
    return Path(p).read_text(encoding="utf-8")


def write(p, s):
    Path(p).parent.mkdir(parents=True, exist_ok=True)
    Path(p).write_text(s, encoding="utf-8")


def sub(p, old, new, count=1):
    s = read(p)
    n = s.count(old)
    if n != count:
        sys.exit(f"ERROR {p}: expected {count} of {old!r}, found {n}")
    write(p, s.replace(old, new))


def resub(p, pattern, new, flags=0, minimum=1):
    s, n = re.subn(pattern, new, read(p), flags=flags)
    if n < minimum:
        sys.exit(f"ERROR {p}: no match for {pattern!r}")
    write(p, s)


# --------------------------------------------------------------------------
# prepare: two upstream patches do not apply to the pluginless profile because
# their context mentions plugin code. Drop those hunks, re-add them in apply.
# --------------------------------------------------------------------------
def drop_hunks(patch, markers):
    path = ROOT / "patches" / patch
    s = path.read_bytes().decode("utf-8")
    dropped = set()
    out = []
    for block in re.split(r"(?m)^(?=diff --git )", s):
        parts = re.split(r"(?m)^(?=@@ )", block)
        keep = [parts[0]]
        for hunk in parts[1:]:
            added = "\n".join(l for l in hunk.split("\n") if l.startswith("+"))
            hit = [m for m in markers if m in added]
            if hit:
                dropped.update(hit)
            else:
                keep.append(hunk)
        if len(keep) > 1 or len(parts) == 1:
            out.append("".join(keep))
    if dropped != set(markers):
        sys.exit(f"ERROR {patch}: hunks not found {set(markers) - dropped}")
    path.write_bytes("".join(out).encode("utf-8"))


if mode == "prepare":
    drop_hunks("feed/custom-feed.patch", [
        "inu_feedHost.loadMoreSearchResults();",
        "public void processDeletedMessages(ArrayList<Integer>",
        "getForwardingMessageObject(currentAccount, true, fmessages.get(i))",
    ])
    drop_hunks("chat/rich-forward.patch", ["RichCopyHelper.interceptForward("])
    print("patches prepared")
    sys.exit(0)

# --------------------------------------------------------------------------
# apply
# --------------------------------------------------------------------------
CHAT = JAVA / "ui/ChatActivity.java"
sub(CHAT, "waitingForLoad.add(lastLoadIndex);\n            if (chatMode == MODE_SEARCH) {",
    "waitingForLoad.add(lastLoadIndex);\n            if (isFeedSearch()) {\n"
    "                inu_feedHost.loadMoreSearchResults();\n            } else if (chatMode == MODE_SEARCH) {")
sub(CHAT, "private void processDeletedMessages(ArrayList<Integer> markAsDeletedMessages, long channelId, boolean sent, boolean thanos) {",
    "public void processDeletedMessages(ArrayList<Integer> markAsDeletedMessages, long channelId, boolean sent, boolean thanos) {")
A = "        final boolean inuCrossAccount = fragment.getCurrentAccount() != currentAccount;\n"
sub(CHAT, A, """        if (isFeedSearch()) {
            for (int i = 0; i < fmessages.size(); i++) {
                MessageObject resolved = desu.inugram.helpers.feed.FeedMessageUtils.getForwardingMessageObject(currentAccount, true, fmessages.get(i));
                if (resolved != null) fmessages.set(i, resolved);
            }
        }
""" + A)
A = ("        int sendResult = 0;\n        if (scheduleDate == 0) {\n"
     "            final int inu_date = desu.inugram.helpers.security.GhostScheduleHelper.forwardDate(")
sub(JAVA / "messenger/SendMessagesHelper.java", A,
    "        if (desu.inugram.helpers.chat.RichCopyHelper.interceptForward(currentAccount, messages, peer, forwardFromMyName, hideCaption, notify, scheduleDate, scheduleRepeatPeriod, replyToTopMsg, video_timestamp, payStars, monoForumPeerId, suggestionParams)) {\n"
    "            return 0;\n        }\n" + A)

# ---- no plugins: drop build references upstream leaves behind ------------------
# settings.gradle always includes the plugin scanner module, which only exists in plugin builds
resub(WT / "settings.gradle",
      r"include ':InuPluginGuard'\r?\nproject\(':InuPluginGuard'\)\.projectDir = file\('\.\./src/plugin-guard'\)\r?\n", "")
# plugin-engine helpers that sit outside the excluded plugin folders
for name in ("PluginScanner", "TelegramEngineMirror", "EnginePackRepository", "InuExternalRuntime", "InuNativePackStager"):
    (FORK / "helpers/update" / f"{name}.kt").unlink()

# ---- settings entry: purple + gear ---------------------------------------
sub(JAVA / "ui/SettingsActivity.java",
    "IconBackgroundColors.ENTINY.top, IconBackgroundColors.ENTINY.bottom, R.drawable.icon_settings_inu",
    "IconBackgroundColors.PURPLE.top, IconBackgroundColors.PURPLE.bottom, R.drawable.ultragram_gear")
p = FORK / "ui/drawer/DrawerLayoutAdapter.kt"
sub(p, "LocaleController.getString(R.string.InuSettings), R.drawable.icon_settings_inu",
    "LocaleController.getString(R.string.InuSettings), R.drawable.ultragram_gear")
p = FORK / "helpers/menu/MenuOrderConfig.kt"
resub(p, r"(R\.string\.InuSettings, )R\.drawable\.icon_settings_inu", r"\1R.drawable.ultragram_gear", minimum=2)
sub(FORK / "ui/settings/InuSettingsActivity.kt", "iconRes = R.drawable.icon_settings_inu", "iconRes = R.drawable.ultragram_gear")

# ---- settings header: logo on solid black, never tinted -------------------
p = FORK / "ui/settings/InuSettingsHeader.kt"
resub(p, r'text = if \(BuildVars\.isBetaApp\(\)\) \{.*?\n        \} else \{\n            "entinyGram"\n        \}',
      'text = "UltraGram"', re.S)
sub(p, "        iconBg.setColor(container)\n        icon.setColorFilter(onContainer)\n",
    "        iconBg.setColor(android.graphics.Color.BLACK)\n        icon.clearColorFilter()\n")

# ---- UltraGram settings page: no "What's new" -----------------------------
p = FORK / "ui/settings/InuSettingsActivity.kt"
resub(p, r"        val whatsNewTitle = .*?\n.*?BUTTON_WHATS_NEW.*?\n        items\.add\(UItem\.asShadow\(null\)\)\n", "")
resub(p, r'\n                SearchRegistry\.Entry\("whats-new".*?\),', "")

# ---- About ----------------------------------------------------------------
p = FORK / "ui/settings/AdditionalSettingsActivity.kt"
sub(p, '"@entinyGram"', f'"@{CHANNEL}"')
sub(p, "https://t.me/entinyGram", f"https://t.me/{CHANNEL}")
resub(p, r"        items\.add\(\n            UItem\.asButton\(\n                BUTTON_GITHUB,.*?\n            \)\n        \)\n", "", re.S)
resub(p, r"        items\.add\(mkTwoLineEntry\(BUTTON_DONATE,.*?\n",
      "        items.add(UItem.asButton(BUTTON_DONATE, R.drawable.entiny_support, LocaleController.getString(R.string.InuDonateRow)))\n")
resub(p, r"        items\.add\(\n            mkTwoLineCheckItem\(\n                TOGGLE_HIDE_DEV_BADGES,.*?\n            \)\n        \)\n        items\.add\(UItem\.asShadow\(null\)\)\n", "", re.S)
sub(p, "BUTTON_DONATE -> SupporterSheet.show(this)", "BUTTON_DONATE -> presentFragment(DonateActivity())")
resub(p, r'\n                SearchRegistry\.Entry\("github".*?\),', "")
resub(p, r'\n                SearchRegistry\.Entry\("hide-dev-badges".*?\),', "")
# no plugin build: remove the "switch to full build" link under Updates
resub(p, r"        if \(BuildConfig\.INU_EXTERNAL_ENGINES \|\| BuildConfig\.INU_BUILD_TYPE == \"debug\"\) return lastChecked\n.*?\n    \}\n\n    private fun checkUpdates",
      "        return lastChecked\n    }\n\n    private fun checkUpdates", re.S)

# ---- Support page: only coin lists ----------------------------------------
def addr(name):
    v = os.environ.get(name, "").strip()
    if v and not re.fullmatch(r"[A-Za-z0-9_\-:]+", v):
        sys.exit(f"ERROR: {name} is not a plain wallet address")
    return v


wallets = {k: addr("DONATE_" + k) for k in ("TON", "EVM", "SOLANA", "TRON", "BITCOIN")}
usdt = [("ton", "TON", "TON"), ("trx", "TRON (TRC-20)", "TRON"), ("solana", "Solana", "SOLANA"),
        ("tether", "Ethereum, BSC, Base", "EVM")]
coins = [("ton", "GRAM (TON)", "TON"), ("bitcoin", "BTC", "BITCOIN"), ("ethereum", "ETH · Ethereum, Base", "EVM"),
         ("bnb_chain", "BNB · BSC", "EVM"), ("solana", "SOL", "SOLANA"), ("trx", "TRX", "TRON")]


def methods(rows, prefix=""):
    return "\n".join(f'        Method(R.drawable.entiny_{i}, "{prefix}{t}", "{wallets[w]}"),' for i, t, w in rows)


write(FORK / "ui/settings/DonateActivity.kt", f'''package desu.inugram.ui.settings

import android.view.View
import desu.inugram.helpers.InuUtils
import org.telegram.messenger.AndroidUtilities
import org.telegram.messenger.LocaleController
import org.telegram.messenger.R
import org.telegram.ui.Components.BulletinFactory
import org.telegram.ui.Components.UItem
import org.telegram.ui.Components.UniversalAdapter

class DonateActivity : SettingsPageActivity() {{

    private class Method(val icon: Int, val title: String, val value: String) {{
        val id = InuUtils.generateId()
        val shown get() = when {{
            value.isEmpty() -> "—"
            value.length <= 26 -> value
            else -> value.take(12) + "…" + value.takeLast(10)
        }}
    }}

    private val usdt = listOf(
{methods(usdt, "USDT · ")}
    )
    private val coins = listOf(
{methods(coins)}
    )

    override fun getTitle(): CharSequence = LocaleController.getString(R.string.InuDonateRow)

    override fun fillItems(items: ArrayList<UItem>, adapter: UniversalAdapter) {{
        items.add(UItem.asHeader("USDT"))
        usdt.forEach {{ items.add(mkTwoLineEntry(it.id, it.icon, it.title, it.shown)) }}
        items.add(UItem.asShadow(null))
        items.add(UItem.asHeader(LocaleController.getString(R.string.InuDonateSectionCoins)))
        coins.forEach {{ items.add(mkTwoLineEntry(it.id, it.icon, it.title, it.shown)) }}
        items.add(UItem.asShadow(null))
    }}

    override fun onClick(item: UItem, view: View, position: Int, x: Float, y: Float) {{
        val method = (usdt + coins).firstOrNull {{ it.id == item.id }} ?: return
        if (method.value.isEmpty()) return
        AndroidUtilities.addToClipboard(method.value)
        BulletinFactory.of(this).createCopyBulletin(LocaleController.getString(R.string.InuDonateCopied)).show()
    }}
}}
''')

# ---- no Logs and debugging --------------------------------------------------
resub(FORK / "ui/settings/schemas/SystemNetworkSchemas.kt", r"\n *link\(R\.string\.InuLogsAndDebug,.*", "")
sub(FORK / "SearchRegistry.kt", "            add(DebugSettingsActivity.PAGE)\n", "")

# ---- no beta / new labels ---------------------------------------------------
p = FORK / "ui/settings/NewFeatureBadges.kt"
resub(p, r"private val SLUGS = setOf\(.*?\n    \)", "private val SLUGS = emptySet<String>()", re.S)
p = FORK / "ui/settings/SettingsBadge.kt"
sub(p, "if (!experimental && !isNew && detail.isNullOrEmpty() && enabledCount == null) return text",
    "if (detail.isNullOrEmpty() && enabledCount == null) return text")
resub(p, r"            if \(experimental\) \{\n.*?\n            \}\n", "", re.S)
resub(p, r"\n            if \(isNew\) append\(.*", "")
p = JAVA / "ui/FilterCreateActivity.java"
# one class draws every stock "NEW" pill: give it zero width and draw nothing
resub(p, r"(class NewSpan extends ReplacementSpan.*?public int getSize\([^{]*\{)", r"\1 if (true) return 0;", re.S)
resub(p, r"(class NewSpan extends ReplacementSpan.*?public void draw\([^{]*\{)", r"\1 if (true) return;", re.S)
sub(JAVA / "ui/Cells/TextCell.java", "public static CharSequence applyNewSpan(CharSequence str, boolean usePaintAlpha) {",
    "public static CharSequence applyNewSpan(CharSequence str, boolean usePaintAlpha) {\n        if (true) return str;")

# ---- no developer / supporter badges (and no calls to the badge server) -----
p = FORK / "helpers/badges/BadgeRegistry.kt"
resub(p, r"fun badgeFor\(rawId: Long\): Badge\? \{", "fun badgeFor(rawId: Long): Badge? {\n        if (true) return null")
resub(p, r"fun init\(account: Int\) \{", "fun init(account: Int) {\n        if (true) return")

# ---- footer text ------------------------------------------------------------
p = FORK / "helpers/update/UpdateHelper.kt"
sub(p, 'return "${getVersionInfoString()}\\nBuilt on: ${BuildVars.BUILD_DATE}"',
    f'return "UltraGram $stockVersionName for Android {ABI}"')

# ---- updates come only from the UltraGram channel ---------------------------
sub(p, 'const val USERNAME = "entinyGramCI"', f'const val USERNAME = "{CHANNEL}"')
resub(p, r"\^entinygram\(\?:-beta\)\?", "^UltraGram(?:-beta)?", minimum=2)
sub(p, 'Regex("""entinyGram\\s+', 'Regex("""UltraGram\\s+')
p = FORK / "helpers/update/ReleaseNotes.kt"
resub(p, r"(private fun fetchJson\(timeoutMs: Int\): JSONArray\? \{)", r"\1\n        if (true) return null")
sub(p, "https://entiny.tech/api/entinygram/changelog", "")

# ---- launcher icon picker: only UltraGram + stock Telegram styles -----------
KEEP = ["DEFAULT", "VINTAGE", "AQUA", "PREMIUM", "TURBO", "NOX", "STOCK", "DISGUISE"]
sub(FORK / "ui/appicons/AppIcons.kt", "        ParanoiaHelper.filterLauncherIcons(icons)\n",
    "        ParanoiaHelper.filterLauncherIcons(icons)\n        icons.retainAll { it.name in setOf("
    + ", ".join(f'"{k}"' for k in KEEP) + ") }\n")
p = JAVA / "ui/Cells/AppIconsSelectorCell.java"
A = "availableIcons.addAll(Arrays.asList(LauncherIconController.LauncherIcon.values()));"
names = '","'.join(KEEP)
sub(p, A, A + "\n        for (int a = availableIcons.size() - 1; a >= 0; a--) {\n"
    f'            if (!java.util.Arrays.asList("{names}").contains(availableIcons.get(a).name())) availableIcons.remove(a);\n'
    "        }")

# no GitHub stats pill pointing at the old repository
resub(FORK / "ui/settings/PillGalleryActivity.kt", r'\n *base\.copy\(name = "GitHub",.*?\n.*?\n *tap = PillAction\(.*?\)\),', "")

# ---- intro circle -----------------------------------------------------------
sub(JAVA / "ui/IntroActivity.java", "0xFFF20C3C); // entinyGram brand color", "0xFF000000); // UltraGram brand color")

# ---- notification icon choice always resolves to the UltraGram mark ---------
resub(FORK / "helpers/NotificationsHelper.kt", r"InuConfig\.NotificationIconItem\.OLD_ENTINYGRAM -> R\.drawable\.icon_notification_old_inu",
      "InuConfig.NotificationIconItem.OLD_ENTINYGRAM -> R.drawable.icon_notification_inu")

# ---- package name, API credentials, maps key ---------------------------------
sub(WT / "TMessagesProj_App/build.gradle", '"ua.entaytion.entinygram"', f'"{PACKAGE}"')
for f in [JAVA / "messenger/ContactsController.java", RES / "xml/auth.xml", RES / "xml/sync_contacts.xml"]:
    resub(f, r"ua\.entaytion\.entinygram", PACKAGE)
api_id, api_hash = os.environ.get("TG_API_ID", "").strip(), os.environ.get("TG_API_HASH", "").strip()
if not (api_id.isdigit() and re.fullmatch(r"[0-9a-f]{32}", api_hash)):
    sys.exit("ERROR: TG_API_ID / TG_API_HASH missing or malformed")
p = JAVA / "messenger/BuildVars.java"
resub(p, r"APP_ID = \d+;", f"APP_ID = {api_id};")
resub(p, r'APP_HASH = "[0-9a-f]+";', f'APP_HASH = "{api_hash}";')
for f in (WT / "TMessagesProj/config").rglob("AndroidManifest*.xml"):
    write(f, read(f).replace("AIzaSyA81BteNJiB2NZoAJzDV4A-dR4tAqWsYuU", "AIzaSyA-t0jLPjUt2FxrA8VPK2EiYHcYcboIR6k"))

# ---- texts -------------------------------------------------------------------
def rename(s):
    s = s.replace("t.me/entinySettings", "t.me/UltraGramSettings")
    s = s.replace("github.com/entinyGram/android", f"t.me/{CHANNEL}")
    s = s.replace("t.me/entinyGram", f"t.me/{CHANNEL}")
    s = re.sub(r'"entinyGramStorage"', f'"{CHANNEL}Storage"', s)
    s = re.sub(r"(?<![/@.A-Za-z0-9_])[eE]ntinyGram(?![A-Za-z0-9_/])", "UltraGram", s)
    return s


MOTTO = {"values": "God is in the details.", "values-fa": "خداوند، در جزئیات است."}
xmls = list(RES.glob("values*/strings*.xml")) + list(SRES.glob("values*/strings*.xml"))
for f in {x.resolve() for x in xmls}:
    s = rename(read(f))
    folder = f.parent.name
    if f.name == "strings_inu.xml":
        if folder in MOTTO:
            s, n = re.subn(r'(<string name="InuSettingsInfo">).*?(</string>)', lambda m: m[1] + MOTTO[folder] + m[2], s)
            if n != 1:
                sys.exit(f"ERROR motto in {f}")
        else:
            s = re.sub(r'\n *<string name="InuSettingsInfo">.*?</string>', "", s)
        s = re.sub(r'(<string name="InuAppIconDescDefault">).*?(</string>)',
                   lambda m: m[1] + ("نماد رسمی UltraGram" if folder == "values-fa" else "The official UltraGram icon") + m[2], s)
    write(f, s)

def literal(s):
    for old, new in (("ua.entaytion.entinygram", PACKAGE), ("entinySettings", "UltraGramSettings"),
                     ("entinygram-", "ultragram-"), (".entiny-", ".ultragram-"), ("Entiny_", "UltraGram_")):
        s = s.replace(old, new)
    s = s.replace('"entinyGram/', '"UltraGram/')
    return rename(s)


code = list(FORK.rglob("*.kt")) + list((ROOT / "src/fork-app").rglob("*.kt")) + \
    list((ROOT / "src/kotlin-osmdroid").rglob("*.kt")) + list(JAVA.rglob("*.java"))
for f in code:
    s = read(f)
    # only inside string literals, so class names and resource ids are untouched
    n = re.sub(r'"(?:[^"\\\n]|\\.)*"', lambda m: literal(m[0]), s)
    if n != s:
        write(f, n)

# ---- artwork -----------------------------------------------------------------
def purge(name):
    for base in (RES, SRES, SRES / "launcher/generated", SRES / "launcher/concepts"):
        for f in base.glob("*/" + name + ".*"):
            if f.is_symlink() or f.is_file():
                f.unlink()


def png(name, image, folder="drawable-xxxhdpi"):
    purge(name)
    (RES / folder).mkdir(exist_ok=True)
    image.save(RES / folder / f"{name}.png", optimize=True)


def xml(name, body, folder="drawable"):
    purge(name)
    write(RES / folder / f"{name}.xml", '<?xml version="1.0" encoding="utf-8"?>\n' + body)


NS = 'xmlns:android="http://schemas.android.com/apk/res/android"'


def original(name):
    for d in ("drawable-xxxhdpi", "drawable-xxhdpi", "drawable-xhdpi"):
        for f in (RES / d).glob(name + ".*"):
            dpi = {"drawable-xxxhdpi": 4, "drawable-xxhdpi": 3, "drawable-xhdpi": 2}[d]
            im = Image.open(f).convert("RGBA")
            box = im.getchannel("A").getbbox()
            return round(im.width * 4 / dpi), round((box[2] - box[0]) * 4 / dpi)
    sys.exit(f"ERROR: stock icon {name} not found")


# sizes follow the stock glyphs so nothing jumps in the layout
for name in ("attach_send", "ic_send", "msg_send", "notification"):
    canvas, width = original(name)
    png(name, logo.glyph(canvas, width))
png("send_plane_24", logo.glyph(96, 84))
png("send_plane_26", logo.glyph(104, 92))
png("send_outline", logo.outline(155, 136))
for n in ("icon_notification_inu", "icon_notification_old_inu"):
    png(n, logo.glyph(96, 90))
png("icon_settings_inu", logo.glyph(96, 88))
for n in ("icon_foreground_inu", "icon_foreground_inu_debug", "icon_foreground_inu_round",
          "icon_foreground_old_inu", "icon_foreground_old_inu_debug", "icon_plane_inu", "icon_plane_old_inu"):
    png(n, logo.glyph(432, 248))
for n in ("icon_background_inu", "icon_background_old_inu"):
    xml(n, f'<shape {NS}><solid android:color="#FF000000"/></shape>\n')
png("inu_intro_logo", logo.on_black(432, 300, circle=True))
png("ultragram_splash", logo.glyph(1152, 600))
png("ultragram_window_logo", logo.glyph(576, 460))
cast = SRES / "assets/cast/default.png"
if cast.exists():
    size = Image.open(cast).size
    card = Image.new("RGBA", size, (0, 0, 0, 255))
    side = min(size)
    card.alpha_composite(logo.glyph(side, side // 2), ((size[0] - side) // 2, (size[1] - side) // 2))
    card.save(cast)

xml("ultragram_window", f'<layer-list {NS}>\n <item><color android:color="#FF000000"/></item>\n'
    ' <item android:width="144dp" android:height="144dp" android:gravity="center">\n'
    '  <bitmap android:src="@drawable/ultragram_window_logo" android:gravity="fill"/></item>\n</layer-list>\n')
xml("ultragram_gear", f'<vector {NS} android:width="24dp" android:height="24dp" android:viewportWidth="28" android:viewportHeight="28">\n'
    ' <group android:translateX="2" android:translateY="2"><path android:fillColor="#FFFFFFFF" android:pathData="'
    "M19.14,12.94c0.04,-0.3 0.06,-0.61 0.06,-0.94s-0.02,-0.64 -0.07,-0.94l2.03,-1.58c0.18,-0.14 0.23,-0.41 0.12,-0.61l-1.92,-3.32"
    "c-0.12,-0.22 -0.37,-0.29 -0.59,-0.22l-2.39,0.96c-0.5,-0.38 -1.03,-0.7 -1.62,-0.94L14.4,2.81C14.36,2.57 14.16,2.4 13.92,2.4h-3.84"
    "c-0.24,0 -0.43,0.17 -0.47,0.41L9.25,5.35C8.66,5.59 8.12,5.92 7.63,6.29L5.24,5.33c-0.22,-0.08 -0.47,0 -0.59,0.22L2.74,8.87"
    "C2.62,9.08 2.66,9.34 2.86,9.48l2.03,1.58C4.84,11.36 4.8,11.69 4.8,12s0.02,0.64 0.07,0.94l-2.03,1.58c-0.18,0.14 -0.23,0.41 -0.12,0.61"
    "l1.92,3.32c0.12,0.22 0.37,0.29 0.59,0.22l2.39,-0.96c0.5,0.38 1.03,0.7 1.62,0.94l0.36,2.54c0.05,0.24 0.24,0.41 0.48,0.41h3.84"
    "c0.24,0 0.44,-0.17 0.47,-0.41l0.36,-2.54c0.59,-0.24 1.13,-0.56 1.62,-0.94l2.39,0.96c0.22,0.08 0.47,0 0.59,-0.22l1.92,-3.32"
    "c0.12,-0.22 0.07,-0.47 -0.12,-0.61L19.14,12.94zM12,15.6c-1.98,0 -3.6,-1.62 -3.6,-3.6s1.62,-3.6 3.6,-3.6s3.6,1.62 3.6,3.6S13.98,15.6 12,15.6z"
    '"/></group>\n</vector>\n')

# icon packs must not swap the send button back to a stock plane
for pack in (SRES / "assets/icon_packs").glob("*.icons"):
    src = zipfile.ZipFile(io.BytesIO(pack.read_bytes()))
    with zipfile.ZipFile(pack, "w", zipfile.ZIP_STORED) as out:
        for info in src.infolist():
            if not re.match(r"(attach_send|ic_send|msg_send|send_plane\w*|send_outline)_solar", info.filename):
                out.writestr(info, src.read(info))

# ---- splash: permanent pure black in every theme variant ----------------------
def splash_style(m, v31):
    body = re.sub(r'\n[ \t]*<item name="android:(windowBackground|windowSplashScreen(?:Background|AnimatedIcon|IconBackgroundColor|BrandingImage))">.*?</item>', "", m[2])
    items = ['<item name="android:windowBackground">@drawable/ultragram_window</item>']
    if v31:
        items += ['<item name="android:windowSplashScreenBackground">#FF000000</item>',
                  '<item name="android:windowSplashScreenAnimatedIcon">@drawable/ultragram_splash</item>']
    return m[1] + body.rstrip() + "".join("\n        " + i for i in items) + "\n    </style>"


styled = 0
for f in {x.resolve() for x in list(RES.glob("values*/*.xml")) + list(SRES.glob("values*/*.xml"))}:
    s = read(f)
    v = re.search(r"-v(\d+)", f.parent.name)
    v31 = bool(v) and int(v[1]) >= 31
    n, c = re.subn(r'(<style name="(?:Theme\.TMessages\.Start[\w.]*|InuSplash\w*)"[^>]*?(?<!/)>)(.*?)</style>',
                   lambda m: splash_style(m, v31), s, flags=re.S)
    if c:
        write(f, n)
        styled += c
if styled < 5:
    sys.exit("ERROR: splash styles not found")

# ---- final audit ---------------------------------------------------------------
left = [f"{f}: {l.strip()[:120]}" for f in {x.resolve() for x in xmls}
        for l in read(f).splitlines() if re.search(r">[^<]*entinygram", l, re.I)]
if left:
    sys.exit("ERROR: old brand still visible:\n" + "\n".join(left))
print(f"UltraGram rebrand applied ({styled} splash styles)")
