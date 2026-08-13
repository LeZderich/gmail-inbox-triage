"""Pipeline labeling archives mail out of Inbox."""

from unittest.mock import MagicMock

import pytest

from email_classificator.application.pipeline import EmailProcessingPipeline


def _pipeline(*, dry_run: bool = False) -> tuple[EmailProcessingPipeline, MagicMock]:
    label_manager = MagicMock()
    label_manager.ensure_label.return_value = "Label_123"
    pipeline = EmailProcessingPipeline(
        repository=MagicMock(),
        heuristic_filter=MagicMock(),
        classifier=MagicMock(),
        deletion_guardian=MagicMock(),
        label_manager=label_manager,
        dry_run=dry_run,
        skip_checkpoint=True,
        checkpoint_path=None,
    )
    return pipeline, label_manager


def test_apply_label_archives_after_category_label():
    pipeline, label_manager = _pipeline()
    pipeline._apply_label("msg1", "Invoices")
    label_manager.ensure_label.assert_called_once_with("Invoices")
    label_manager.apply_labels_to_message.assert_called_once_with("msg1", ["Label_123"])
    label_manager.archive_message.assert_called_once_with("msg1")


def test_apply_label_does_not_archive_if_apply_fails():
    pipeline, label_manager = _pipeline()
    label_manager.apply_labels_to_message.side_effect = RuntimeError("gmail down")
    with pytest.raises(RuntimeError, match="gmail down"):
        pipeline._apply_label("msg1", "Invoices")
    label_manager.archive_message.assert_not_called()


def test_apply_label_dry_run_does_not_touch_gmail():
    pipeline, label_manager = _pipeline(dry_run=True)
    pipeline._apply_label("msg1", "Invoices")
    label_manager.ensure_label.assert_not_called()
    label_manager.apply_labels_to_message.assert_not_called()
    label_manager.archive_message.assert_not_called()
