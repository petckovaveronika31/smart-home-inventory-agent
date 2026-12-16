from app import main, storage


def prepare_storage(monkeypatch, tmp_path):
    monkeypatch.setattr(
        storage,
        "DATA_FILE",
        tmp_path / "inventory.json",
    )


def test_help_command(capsys, monkeypatch, tmp_path):
    prepare_storage(monkeypatch, tmp_path)

    inputs = iter(["help", "exit"])
    monkeypatch.setattr("builtins.input", lambda _: next(inputs))

    main.main()

    output = capsys.readouterr().out

    assert "Доступные команды" in output
    assert "До свидания!" in output


def test_unknown_command(capsys, monkeypatch, tmp_path):
    prepare_storage(monkeypatch, tmp_path)

    inputs = iter(["unknown", "exit"])
    monkeypatch.setattr("builtins.input", lambda _: next(inputs))

    main.main()

    output = capsys.readouterr().out

    assert "Неизвестная команда" in output
    assert "До свидания!" in output


def test_invalid_arguments(capsys, monkeypatch, tmp_path):
    prepare_storage(monkeypatch, tmp_path)

    inputs = iter(["add Молоко abc 2027-12-31", "exit"])
    monkeypatch.setattr("builtins.input", lambda _: next(inputs))

    main.main()

    output = capsys.readouterr().out

    assert "целым числом" in output
    assert "До свидания!" in output


def test_corrupted_storage(capsys, monkeypatch, tmp_path):
    data_file = tmp_path / "inventory.json"
    data_file.write_text("{invalid json", encoding="utf-8")

    monkeypatch.setattr(storage, "DATA_FILE", data_file)

    main.main()

    output = capsys.readouterr().out

    assert "Ошибка хранилища" in output


def test_chat_success(capsys, monkeypatch, tmp_path):
    prepare_storage(monkeypatch, tmp_path)

    monkeypatch.setattr(
        main.chat.llm_api,
        "get_chat_response",
        lambda messages: "Привет! Чем помочь?",
    )

    inputs = iter(["chat", "Привет", "/exit", "exit"])
    monkeypatch.setattr("builtins.input", lambda _: next(inputs))

    main.main()

    output = capsys.readouterr().out

    assert "Привет! Чем помочь?" in output
    assert "Выход из чата" in output


def test_chat_clear_history(capsys, monkeypatch, tmp_path):
    prepare_storage(monkeypatch, tmp_path)

    received_messages = []

    def fake_response(messages):
        received_messages.append(messages)
        return "Ответ"

    monkeypatch.setattr(
        main.chat.llm_api,
        "get_chat_response",
        fake_response,
    )

    inputs = iter(
        [
            "chat",
            "Первое сообщение",
            "/clear",
            "Второе сообщение",
            "/exit",
            "exit",
        ]
    )
    monkeypatch.setattr("builtins.input", lambda _: next(inputs))

    main.main()

    assert len(received_messages) == 2
    assert len(received_messages[0]) == 2
    assert len(received_messages[1]) == 2
    assert received_messages[1][-1]["content"] == "Второе сообщение"


def test_chat_api_error(capsys, monkeypatch, tmp_path):
    prepare_storage(monkeypatch, tmp_path)

    def fake_response(messages):
        raise RuntimeError("Ошибка подключения")

    monkeypatch.setattr(
        main.chat.llm_api,
        "get_chat_response",
        fake_response,
    )

    inputs = iter(["chat", "Привет", "/exit", "exit"])
    monkeypatch.setattr("builtins.input", lambda _: next(inputs))

    main.main()

    output = capsys.readouterr().out

    assert "Ошибка чата" in output
    assert "Выход из чата" in output


def test_chat_history_limit(capsys, monkeypatch, tmp_path):
    prepare_storage(monkeypatch, tmp_path)

    received_messages = []

    def fake_response(messages):
        received_messages.append(messages)
        return "Ответ"

    monkeypatch.setattr(
        main.chat.llm_api,
        "get_chat_response",
        fake_response,
    )

    chat_inputs = ["chat"]
    chat_inputs.extend([f"Сообщение {i}" for i in range(1, 13)])
    chat_inputs.extend(["/exit", "exit"])

    inputs = iter(chat_inputs)
    monkeypatch.setattr("builtins.input", lambda _: next(inputs))

    main.main()

    last_request = received_messages[-1]

    assert len(last_request) == 22
    assert last_request[0]["role"] == "system"
    assert last_request[1]["content"] == "Сообщение 2"
    assert last_request[-1]["content"] == "Сообщение 12"
