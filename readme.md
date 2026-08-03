# Discord Voice Guardian Bot

A production-quality Discord bot that monitors voice channels, collects detailed voice activity statistics, and automatically detects AFK users through an interactive verification system.

Built with **Python 3.13**, **discord.py 2.x** and **Supabase (PostgreSQL)**.

## Overview

Discord Voice Guardian Bot provides comprehensive voice channel monitoring with real-time tracking, automatic AFK detection, and detailed statistics. The bot helps server administrators maintain voice channel activity, identify inactive members, and track voice usage patterns across multiple Discord servers.

---

## Key Features

- **Precise Voice Tracking** — Event-driven tracking of voice channel joins, leaves, and switches with millisecond precision
- **Comprehensive Activity Monitoring** — Tracks VC time, mute, deafen, streaming, camera, Discord activity, and AFK time per member
- **Automatic AFK Detection** — Configurable interval checks identify inactive users with an interactive "I'm Here" verification system
- **Persistent Verification** — AFK verification buttons survive bot restarts and Discord gateway reconnects
- **Interactive Setup Wizard** — Configure all settings directly in Discord with embeds, selects, buttons, and modals (`/setup`, `/config`)
- **Detailed Statistics** — Per-member `/stats` command with comprehensive voice activity breakdown
- **Paginated Leaderboards** — `/leaderboard` shows rankings across multiple categories (VC time, streaming, activity, AFK, etc.)
- **Crash-Safe Operation** — Sessions are synchronized to the database every 30–60 seconds and automatically recovered on restart
- **Multi-Guild Scalable** — Clean service-layer architecture with in-memory runtime cache and minimal database queries

---

## Architecture

The bot follows a clean separation of concerns with distinct layers:

```
Core Services:
├── Event handling (core/events.py)
├── Discord client (core/bot.py)
├── Session tracking (core/tracker.py)
├── AFK detection policies (core/afk.py)
└── Background tasks (tasks/)

Discord Interface:
├── Slash commands (commands/)
├── Interactive views (views/)
├── Embed builders (views/embeds.py)
└── UI components (views/*)

Data & Business Logic:
├── Database services (services/*)
├── Guild management (services/guild_service.py)
├── Session lifecycle (services/session_service.py)
├── Voice event processing (services/voice_service.py)
└── Statistics & leaderboards (services/stats_service.py)

Utilities:
├── Runtime cache (database/cache.py)
├── Supabase integration (database/supabase.py)
├── Background loops (tasks/*)
└── Helper functions (utils/*)
```

**Runtime Flow:**
1. Discord gateway events → `core/events.py` → `services/voice_service.py`
2. Voice events → `services/session_service.py` → Runtime cache
3. Periodic sync → `tasks/sync_loop.py` → Database
4. Database operations → `services/database_service.py` → Supabase

All durations are derived from **event timestamps** (never polling), ensuring perfect accuracy. The runtime cache holds active sessions in RAM, while the synchronizer persists them every 30–60 seconds, on leave, on shutdown, and on reconnect.

---

## Requirements

- **Python 3.13+**
- **Supabase Project** (free tier is fine)
- **Discord Bot Application**
- **Bot permissions** as specified below

---

## Installation

### Step 1: Clone the Repository

```bash
git clone <repository-url>
cd voice-guardian-bot
```

### Step 2: Set Up Virtual Environment

```bash
# Windows
python -3.13 -m venv .venv
.venv\Scripts\activate

# macOS / Linux
source .venv/bin/activate
```

### Step 3: Install Dependencies

```bash
pip install -r requirements.txt
```

---

## Environment Configuration

Copy the example file to `.env` and fill in your credentials:

```bash
cp .env.example .env
```

### Required Environment Variables

| Variable | Type | Description |
|----------|------|-------------|
| `DISCORD_TOKEN` | string | Bot token from Discord Developer Portal |
| `SUPABASE_URL` | string | Project URL from Supabase → Settings → API |
| `SUPABASE_KEY` | string | Supabase service role key (recommended) |

### Optional Environment Variables

| Variable | Type | Default | Description |
|----------|------|---------|-------------|
| `LOG_LEVEL` | string | `INFO` | `DEBUG`, `INFO`, `WARNING`, `ERROR`, `CRITICAL` |
| `PRESENCE_INTENT` | boolean | `true` | Enable Presence intent for Discord Activities tracking |
| `SYNC_INTERVAL_SECONDS` | integer | `45` | Database sync interval (30-60 seconds) |
| `AFK_LOOP_TICK_SECONDS` | integer | `15` | AFK detection interval (10-60 seconds) |
| `CLEANUP_INTERVAL_SECONDS` | integer | `300` | Cache cleanup interval (60+ seconds) |

> **Important:** Use the Supabase **service role key** instead of the anon key to avoid Row Level Security restrictions. The service role allows the bot to write to all tables without additional policies.

---

## Discord Bot Setup

### Create a Bot Application

1. Visit <https://discord.com/developers/applications>
2. Click "New Application" and give it a descriptive name
3. Go to "Bot" tab and click "Reset Token" (if needed)
4. Copy the token and store it securely (it's your `DISCORD_TOKEN`)

### Configure Privileged Intents

Enable these intents in the Developer Portal → Bot page:

- ✅ **Server Members Intent** (required for member tracking)
- ✅ **Presence Intent** (required when `PRESENCE_INTENT=true`)

### Configure OAuth2 Scopes

Set up OAuth2 with these scopes:
- `bot`
- `applications.commands`

### Generate Invite URL

Use this URL to invite the bot to servers:

```
https://discord.com/oauth2/authorize?client_id=YOUR_CLIENT_ID&scope=bot%20applications.commands&permissions=4228717557856384
```

### Required Bot Permissions

The invite includes these permissions (integer `4228717557856384`):

- View Channels
- Send Messages
- Read Message History
- Connect
- Move Members
- Use External Emojis

Administrators run the setup commands; every action verifies permissions before executing.

---

## Supabase Database Setup

### Step 1: Create a Supabase Project

1. Visit <https://supabase.com>
2. Create a new project (free tier is sufficient)
3. Wait for project initialization

### Step 2: Run the Database Schema

Open the **SQL Editor** in your Supabase project and run the contents of `database/schema.sql`.

This creates:

- **5 tables:**
  - `guild_settings` - Voice monitoring configuration per guild
  - `users` - User statistics and activity summaries
  - `sessions` - Active and historical voice sessions
  - `afk_logs` - AFK detection events and outcomes
  - `activity_logs` - Discord activity events

- **1 function:**
  - `increment_user_stats()` - Atomic, crash-safe aggregate updates

### Step 3: Configure Environment Variables

Copy the project **URL** and **API key** from Supabase → Settings → API into your `.env` file.

---

## Bot Commands

All commands are available as slash commands in Discord:

| Command | Permission | Description |
|---------|------------|-------------|
| `/setup` | Admin | Opens interactive setup wizard to configure voice monitoring |
| `/config` | Admin | Reopens wizard with current values for editing |
| `/stats [member]` | Everyone | Shows detailed voice statistics for a member (or yourself) |
| `/leaderboard` | Everyone | Displays paginated leaderboards by category (VC time, stream, activity, AFK, etc.) |
| `/reset` | Admin | Resets user/guild/all statistics (with confirmation) |
| `/ping` | Everyone | Shows latency, uptime, and database health status |

### Setup Wizard Flow

The `/setup` command guides you through 7 configuration steps:

1. **Select Tracked Voice Channels** — Leave empty to monitor all channels
2. **Select AFK Voice Channel** — Where inactive users will be moved
3. **Choose AFK Interval** — How often to check for inactive users (default: 5 minutes)
4. **Set Verification Timeout** — Time limit for AFK verification (default: 60 seconds)
5. **Select Ignored Roles** — Skip members with these roles from AFK detection
6. **Select Ignored Users** — Skip these specific users from AFK detection
7. **Confirm & Customize** — Review selections, exclude additional channels, or toggle "skip users with camera on"

Every choice remains editable later using `/config`.

---

## AFK Detection System

### How It Works

1. **Scheduled Checks:** Every configured interval, the bot checks all monitored users in tracked voice channels
2. **Activity Exceptions:** Users who are streaming, running Discord Activities, or (optionally) on camera are automatically skipped and their timers are reset
3. **Verification Request:** For inactive users, the bot sends an embed mentioning the user with an "I'm Here" button
4. **User Response:** Only the mentioned user can click the button; others get an ephemeral error
5. **Success Handling:** On successful verification, the message is disabled and tracking continues
6. **Timeout Handling:** After the timeout, the user is moved to the AFK channel, their AFK counter is incremented, and the event is logged

### Verification Details

- **Persistence:** AFK verification buttons survive bot restarts and are reattached to their original messages
- **Security:** Only the mentioned user can respond for themselves
- **Timeout:** Configurable per-guild (default: 60 seconds)
- **Logging:** All AFK events are logged to the database for audit trails

---

## Runtime Behavior

### Startup Sequence

On startup, the bot performs these actions in order:

1. **Database Connection** — Connects to Supabase and initializes all services
2. **Discord Gateway** — Connects to Discord and registers persistent components
3. **Component Registration** — Registers the AFK verification button and all slash commands
4. **Session Recovery** — Scans existing voice channels and resumes tracking for active members
5. **Background Services** — Starts the AFK sweep, database synchronizer, and cleanup loops

### Data Synchronization

- **Session Persistence:** Active sessions are synchronized to the database every 30–60 seconds
- **Event-Driven Updates:** Database writes occur on leave, shutdown, and reconnect
- **Atomic Operations:** All statistics updates use atomic database functions for crash safety
- **Cache Invalidation:** Runtime cache is periodically cleaned of stale entries

---

## Logging

The bot produces comprehensive logs at multiple levels:

### Log Locations

- **File Logs:** Rotating files in `logs/` (`guardian.log`, max 10 MiB per file, 5 backups)
- **Console Logs:** Real-time output for monitoring
- **Log Levels:** Controlled by `LOG_LEVEL` environment variable

### Log Categories

- **Bot Core:** Startup, shutdown, and main processing events
- **Voice Events:** Channel joins, leaves, moves, and activity tracking
- **AFK Detection:** Verification requests, responses, and timeouts
- **Database Operations:** Sync failures, retries, and health checks
- **Command Execution:** Admin actions and user interactions

---

## Development & Testing

### Project Layout

```
voice-guardian-bot/
├── bot.py                          # Application entry point
├── config.py                       # Environment/config loader
├── database/                       # Database schema and models
│   ├── schema.sql                 # SQL database schema
│   ├── models.py                  # Pydantic data models
│   └── cache.py                   # Runtime cache implementation
├── core/                           # Core bot functionality
│   ├── bot.py                      # Discord client implementation
│   ├── events.py                   # Event registration and handling
│   ├── tracker.py                  # Voice session tracking
│   ├── afk.py                      # AFK detection logic
│   ├── scheduler.py                # Background task management
│   ├── timers.py                   # Time utilities
│   └── startup.py                  # Startup recovery
├── services/                       # Business logic services
│   ├── afk_service.py              # AFK verification actions
│   ├── database_service.py         # Supabase database access
│   ├── guild_service.py            # Guild settings management
│   ├── session_service.py          # Voice session lifecycle
│   ├── stats_service.py            # Statistics and leaderboards
│   └── voice_service.py            # Voice event processing
├── commands/                       # Discord slash commands
│   ├── setup.py                    # Setup wizard
│   ├── config.py                   # Configuration editor
│   ├── stats.py                    # Statistics display
│   ├── leaderboard.py              # Leaderboards
│   ├── reset.py                    # Statistics reset
│   └── ping.py                      # Bot status
├── views/                          # Discord UI components
│   ├── setup_view.py               # Setup wizard interface
│   ├── afk_button.py               # AFK verification button
│   ├── dropdowns.py                # Select menu factories
│   ├── modals.py                   # Modal dialogs
│   └── embeds.py                   # Embed builders
├── tasks/                          # Background loops
│   ├── afk_loop.py                 # AFK detection sweep
│   ├── sync_loop.py                # Database synchronizer
│   └── cleanup_loop.py             # Cache cleanup
├── utils/                          # Utility functions
│   ├── constants.py                # Configuration constants
│   ├── formatting.py               # Text formatting helpers
│   ├── permissions.py              # Permission checking
│   ├── helpers.py                   # General utilities
│   └── validators.py              # Input validation
└── assets/                        # Bot resources
    └── icons/                      # Bot icons and assets
```

### Running Tests

To run the bot's test suite:

```bash
# If a test script exists
python -m pytest

# Or check for test runner in package.json/pyproject.toml
test
```

Check the project's documentation for specific test commands and configurations.

---

## Troubleshooting

### Common Issues

#### Bot Won't Start

1. **Check Environment Variables:** Ensure `.env` file exists with all required variables
2. **Verify Bot Token:** Copy the exact token from Discord Developer Portal (no extra spaces)
3. **Network Issues:** Check firewall allows Discord connections (ports 443, 6713, 6972)
4. **Database Connection:** Verify Supabase URL and key are correct and have proper permissions

#### Database Sync Failures

1. **Connection Limits:** Supabase may rate-limit frequent connections
2. **Schema Updates:** Ensure `database/schema.sql` has been run after any schema changes
3. **RLS Policies:** If using anon key, ensure Row Level Security policies permit bot operations

#### AFK Detection Not Working

1. **Permissions:** Ensure bot can move members in target channels
2. **Channel Tracking:** Verify the voice channel is in tracked channels list
3. **Activity Detection:** Check `PRESENCE_INTENT` setting if using Discord activities
4. **Interval Settings:** Ensure AFK interval is configured correctly

### Getting Help

- **Documentation:** Check this README for setup and configuration details
- **Code Comments:** Many files have detailed comments explaining implementation
- **Issue Tracker:** Report bugs or feature requests through the project's issue system

---

## License

Discord Voice Guardian Bot is open source software licensed under the MIT License.

See the LICENSE file for full terms and conditions.

---