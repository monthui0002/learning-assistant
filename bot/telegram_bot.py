"""Telegram bot application bootstrap."""

from __future__ import annotations

from telegram.ext import Application, CallbackQueryHandler, CommandHandler

from bot.commands import BotCommands


def build_application(token: str, commands: BotCommands) -> Application:
    """Create and configure telegram application handlers."""
    application = Application.builder().token(token).build()

    application.add_handler(CommandHandler("start", commands.start))
    application.add_handler(CommandHandler("trending", commands.trending))
    application.add_handler(CommandHandler("devnews", commands.devnews))
    application.add_handler(CommandHandler("repos", commands.repos))
    application.add_handler(CommandHandler("learn", commands.learn))
    application.add_handler(CommandHandler("menu", commands.menu))
    application.add_handler(CallbackQueryHandler(commands.callback_router))

    application.add_error_handler(commands.error_handler)
    return application
