// Local fallback for known editing operations; never dispatch arbitrary scripts or tool-management commands.
import assert from 'node:assert/strict'

const reads = new Set([
  'get_project_info', 'list_project_items', 'list_sequences', 'get_active_sequence',
  'list_sequence_tracks', 'get_sequence_settings', 'get_timeline_summary', 'get_sequence_structure',
  'get_clip_properties', 'get_selected_clips', 'list_clip_effects', 'get_keyframes',
  'read_sequence_captions', 'list_markers', 'check_offline_media', 'get_sequence_in_out_points'
])
const edits = new Set([
  'import_media', 'create_sequence', 'duplicate_sequence', 'add_to_timeline',
  'move_clip', 'trim_clip', 'split_clip', 'razor_timeline_at_time', 'create_caption_track',
  'add_marker', 'add_keyframe', 'adjust_audio_levels', 'add_audio_keyframes', 'save_project'
])

export function modeFor(name) {
  if (reads.has(name)) return 'read'
  if (edits.has(name)) return 'edit'
  return 'mcp-only'
}

export function checkedArgs(mode, name, job, check) {
  assert(['read','edit'].includes(mode) && modeFor(name) === mode, 'Unsupported operation or incorrect mode')
  assert(check.success && check.project?.path, 'Open a saved project in Premiere Pro first')
  assert.equal(job.project, check.project.path, 'Project changed')
  assert.equal(job.sequenceId, check.activeSequence?.id ?? null, 'Active sequence changed')
  const args = job.arguments
  assert(args && typeof args === 'object' && !Array.isArray(args), 'Expected an arguments object')
  if ('sequenceId' in args) assert.equal(args.sequenceId,job.sequenceId,'Different target sequence')
  if (mode === 'edit') {
    assert.equal(check.readOnly, false, 'Read-only or unknown project state')
    if (!['import_media','create_sequence','save_project'].includes(name))
      assert(job.sequenceId, 'Open the target sequence first')
  }
  return args
}
