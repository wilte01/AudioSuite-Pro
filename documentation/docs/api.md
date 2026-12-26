# API reference

One section per top-level module in `audio_suite_shared`: the package every
tool imports, and the only package whose surface a tool author is expected to
use. The `security` package's modules are not API pages. The list is exhaustive
on purpose — `tests/test_api_reference.py` fails when a top-level shared module
exists that this page does not render, so a new shared module cannot ship
undocumented — and `tests/test_docs_build.py` builds this page with Sphinx and
fails on any parser warning, so a malformed docstring cannot ship either.

## Downstream typing fixture

`typing_consumer/consumer.py` is not part of the distribution and nothing
imports it at runtime. It imports `audio_suite_shared` from outside the package
and pins the public signatures a downstream caller relies on with
`assert_type`, so a dropped or `Any`-widened annotation fails a type check
instead of quietly weakening every consumer. It sits outside `tests/` because
`[tool.mypy] exclude` drops that tree: the bare `mypy .` gate is what checks it.
`tests/test_py_typed.py` also runs the same consumer against the built wheel's
contents, with a control that removes a module from that copy, so the PEP 561
claim is proven from where a consumer actually stands.

## Output contracts

```{automodule} audio_suite_shared.cli_schema
:members:
```

```{automodule} audio_suite_shared.cli_dataclasses
:members:
```

```{automodule} audio_suite_shared.run_outcome
:members:
```

```{automodule} audio_suite_shared.text_utils
:members:
```

## CLI plumbing

```{automodule} audio_suite_shared.cli_app
:members:
```

```{automodule} audio_suite_shared.cli_base
:members:
```

```{automodule} audio_suite_shared.cli_helpers
:members:
```

```{automodule} audio_suite_shared.run_lock
:members:
```

```{automodule} audio_suite_shared.run_stop
:members:
```

```{automodule} audio_suite_shared.console_window
:members:
```

```{automodule} audio_suite_shared.analysis_cli
:members:
```

```{automodule} audio_suite_shared.doctor_cli
:members:
```

```{automodule} audio_suite_shared.artwork_cli
:members:
```

```{automodule} audio_suite_shared.cue_cli
:members:
```

```{automodule} audio_suite_shared.plugins_cli
:members:
```

## Cue sheets

```{automodule} audio_suite_shared.cue_generator
:members:
```

```{automodule} audio_suite_shared.cue_parser
:members:
```

```{automodule} audio_suite_shared.cue_split
:members:
```

## Tags

```{automodule} audio_suite_shared.tag_templates
:members:
```

```{automodule} audio_suite_shared.music_keys
:members:
```

## Metadata providers

```{automodule} audio_suite_shared.metadata_providers
:members:
```

```{automodule} audio_suite_shared.discogs_token_window
:members:
```

## Configuration, theme and release notes

```{automodule} audio_suite_shared.suite_config
:members:
```

```{automodule} audio_suite_shared.styles
:members:
```

```{automodule} audio_suite_shared.whats_new
:members:
```

## Install, startup and host capabilities

```{automodule} audio_suite_shared.suite_paths
:members:
```

```{automodule} audio_suite_shared.licences
:members:
```

```{automodule} audio_suite_shared.licences_cli
:members:
```

```{automodule} audio_suite_shared.native_library
:members:
```

```{automodule} audio_suite_shared.install_map
:members:
```

```{automodule} audio_suite_shared.runtime_check
:members:
```

```{automodule} audio_suite_shared.platform_support
:members:
```

```{automodule} audio_suite_shared.platform_utils
:members:
```

```{automodule} audio_suite_shared.system_requirements
:members:
```

```{automodule} audio_suite_shared.ffmpeg
:members:
```

```{automodule} audio_suite_shared.app_bootstrap
:members:
```

```{automodule} audio_suite_shared.logging_setup
:members:
```

```{automodule} audio_suite_shared.launch_failure
:members:
```

```{automodule} audio_suite_shared.secret_store
:members:
```

```{automodule} audio_suite_shared.launcher
:members:
```

```{automodule} audio_suite_shared.preflight
:members:
```

```{automodule} audio_suite_shared.venv_bootstrap
:members:
```

```{automodule} audio_suite_shared.project_version
:members:
```

## Processes, threads and resources

```{automodule} audio_suite_shared.resource_manager
:members:
```

```{automodule} audio_suite_shared.secure_subprocess
:members:
```

```{automodule} audio_suite_shared.subprocess_utils
:members:
```

```{automodule} audio_suite_shared.optional_deps
:members:
```

```{automodule} audio_suite_shared.constants
:members:
```

## Analysis

```{automodule} audio_suite_shared.analysis_loader
:members:
```

```{automodule} audio_suite_shared.audio_probe
:members:
```

```{automodule} audio_suite_shared.exceptions
:members:
```

```{automodule} audio_suite_shared.gpu_utils
:members:
```

## Audio formats and DSP

```{automodule} audio_suite_shared.audio_formats
:members:
```

```{automodule} audio_suite_shared.audio_conversion
:members:
```

```{automodule} audio_suite_shared.channel_ops
:members:
```

```{automodule} audio_suite_shared.channel_matrix
:members:
```

```{automodule} audio_suite_shared.audio_playback
:members:
```

```{automodule} audio_suite_shared.dsp_chain
:members:
```

```{automodule} audio_suite_shared.dsp_dynamics
:members:
```

```{automodule} audio_suite_shared.dsp_eq
:members:
```

```{automodule} audio_suite_shared.dsp_models
:members:
```

```{automodule} audio_suite_shared.dsp_time_pitch
:members:
```

```{automodule} audio_suite_shared.lossless_gain
:members:
```

```{automodule} audio_suite_shared.trace_selection
:members:
```

```{automodule} audio_suite_shared.waveform_edits
:members:
```

```{automodule} audio_suite_shared.asx_stub
:members:
```

## Tag reading and writing

```{automodule} audio_suite_shared.tag_helper
:members:
:exclude-members: AudioTagError
```

```{automodule} audio_suite_shared.tag_handler_factory
:members:
```

```{automodule} audio_suite_shared.tag_helper_base
:members:
```

```{automodule} audio_suite_shared.tag_helper_reader
:members:
```

```{automodule} audio_suite_shared.tag_helper_writer
:members:
```

```{automodule} audio_suite_shared.replaygain_tags
:members:
```

```{automodule} audio_suite_shared.tag_copy
:members:
```

```{automodule} audio_suite_shared.tag_helper_mp3
:members:
```

```{automodule} audio_suite_shared.tag_helper_mp4
:members:
```

```{automodule} audio_suite_shared.tag_helper_vorbis
:members:
```

```{automodule} audio_suite_shared.tag_helper_apev2
:members:
```

```{automodule} audio_suite_shared.tag_helper_iffid3
:members:
```

```{automodule} audio_suite_shared.tag_helper_dsf
:members:
```

```{automodule} audio_suite_shared.tag_helper_asf
:members:
```

```{automodule} audio_suite_shared.tag_helper_art
:members:
```

```{automodule} audio_suite_shared.tag_field_engine
:members:
```

```{automodule} audio_suite_shared.lrc_handler
:members:
```

## Batch processing and undo

```{automodule} audio_suite_shared.file_processor_base
:members:
```

```{automodule} audio_suite_shared.file_discovery
:members:
```

```{automodule} audio_suite_shared.parallel_pool
:members:
```

```{automodule} audio_suite_shared.inplace_workflow
:members:
```

```{automodule} audio_suite_shared.reporting
:members:
```

```{automodule} audio_suite_shared.batch_undo
:members:
```

```{automodule} audio_suite_shared.sqlite_helpers
:members:
```

```{automodule} audio_suite_shared.undo_schema
:members:
```

```{automodule} audio_suite_shared.undo_records
:members:
```

```{automodule} audio_suite_shared.undo_revert
:members:
```

```{automodule} audio_suite_shared.error_recovery
:members:
```

```{automodule} audio_suite_shared.error_logger
:members:
```

## Tool and tab scaffolding

```{automodule} audio_suite_shared.tool_plugin
:members:
```

```{automodule} audio_suite_shared.run_report
:members:
```

## Plugins

```{automodule} audio_suite_shared.plugin_system
:no-members:
```

```{automodule} audio_suite_shared.plugin_system.models
:members:
```

```{automodule} audio_suite_shared.plugin_system.loader
:members:
```

```{automodule} audio_suite_shared.plugin_system.registry
:members:
```

```{automodule} audio_suite_shared.plugin_system.extension_points
:members:
```

```{automodule} audio_suite_shared.plugin_host
:no-members:
```

```{automodule} audio_suite_shared.plugin_host.scan
:members:
```

```{automodule} audio_suite_shared.plugin_host.chain
:members:
```

```{automodule} audio_suite_shared.plugin_host.state
:members:
```

```{automodule} audio_suite_shared.plugin_host.render
:members:
```

```{automodule} audio_suite_shared.plugin_host.worker
:members:
```

```{automodule} audio_suite_shared.plugin_host.runner
:members:
```

## Guides

```{automodule} audio_suite_shared.guide_links
:members:
```

```{automodule} audio_suite_shared.guide_viewer
:members:
```

## Tk helpers

```{automodule} audio_suite_shared.suite_app
:members:
```

```{automodule} audio_suite_shared.ui_common
:members:
```

```{automodule} audio_suite_shared.ui_tabs
:members:
```

```{automodule} audio_suite_shared.ui_rows
:members:
```

```{automodule} audio_suite_shared.parameter_spec
:members:
```

```{automodule} audio_suite_shared.ui_dialogs
:members:
```

```{automodule} audio_suite_shared.ui_presets
:members:
```

```{automodule} audio_suite_shared.ui_helpers
:members:
```

```{automodule} audio_suite_shared.event_pump
:members:
```

```{automodule} audio_suite_shared.ui_audition
:members:
```

```{automodule} audio_suite_shared.ui_driver_controls
:members:
```

```{automodule} audio_suite_shared.undo_gui
:members:
```

```{automodule} audio_suite_shared.thread_safe_slot_var
:members:
```
