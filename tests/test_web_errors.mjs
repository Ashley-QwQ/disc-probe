import assert from 'node:assert/strict';
import {test} from 'node:test';
import {errorHTML, errorRules, explain} from '../discprobe/web/home/kit/errors.mjs';
import {explainBurnFailure} from '../discprobe/web/home/burn-preflight.js';

test('a failed job start keeps the HTTP status, code and diagnostic', async () => {
  globalThis.location = {search:''};
  const {request} = await import('../discprobe/web/home/api.js');
  const fetch = globalThis.fetch;
  const data = {error:'Could not start the job process.', code:'job_start_failed', detail:'executable diagnostic'};
  globalThis.fetch = async () => Response.json(data, {status:500});
  try {
    await assert.rejects(request('/api/run', {}), error => {
      assert.equal(error.status, 500);
      assert.equal(error.code, data.code);
      assert.equal(error.detail, data.detail);
      assert.equal(explain(error, 'en').detail, `${data.error}\n${data.detail}`);
      return true;
    });
  } finally { globalThis.fetch = fetch; delete globalThis.location; }
});

// Verbatim core messages, with representative substituted values for f-strings.
const samples = [
  ['module_load_failed'],
  ['disk_full', 'Not enough disk space on D:.'],
  ['permission_denied', 'Permission denied for this path.'],
  ['file_in_use', 'The file is in use.'],
  ['path_not_found', 'This path was not found.'],
  ['command_line_too_long', 'The job command line is too long.'],
  ['job_start_failed', 'Could not start the job process.'],
  ['job_io_failed', 'Job file I/O failed. [output.iso]'],
  ['invalid effect', 'unknown effect'],
  ['at most 256 selections and 1024 assignments'],
  ['at most 16 layers and 256 materials'],
  ['size/pitch out of range'],
  ['angle out of range'],
  ['invalid layer transform', 'invalid layer height'],
  ['mask grid', 'mask bits', 'mask dimensions'],
  ['unknown assignment target'],
  ['duplicate material id', 'unknown material', 'material must be a supported hex byte texture', 'colour fill needs distinct known material IDs'],
  ['colour picture needs a phone and shooting height in scene.rig'],
  ['colour texture 0A is missing from the active colour table; select --table FILE'],
  ['invalid native template layer', 'SVG requires the page raster fallback beside the original'],
  ['this action has no Blu-ray path', 'The check disc is for DVD only'],
  ['EXTRAPOLATION: outside measured intervals'],
  ['This geo result measured an audio track burned by DiscImageStudio'],
  ['invalid titles'],
  ['No picture overlaps the writable ring.', 'Invalid card dimensions.'],
  ['action is not allowed', 'argument is not allowed', '不允许的参数'],
  ['job I/O failed', '任务文件读写失败'],
  ['invalid request size', '无效的请求大小', 'request body ended early'],
  ['confirm the files list before exporting', 'files changed; review and confirm the files list again'],
  ['files margin must be 0 <= X < 1 (inner placement requires 0)', 'Invalid Joliet filename: bad', 'Use a local folder, without links or junctions'],
  ['invalid write speed (multiples of 1x)'],
  ['valid burn token required', 'burn token does not match the action, drive, media or ISO'],
  ['The ISO was cleared. Rebuild it to use it again.', 'The ISO file is missing. Rebuild it before reading the disc again.', 'iso_cleaned'],
  ['An image already exists at that path.'],
  ['Rebuild saved images on the computer running disc-probe.'],
  ['iso_recipe_unavailable', 'Choose a saved image record.'],
  ['the radius range was measured, but the angle correction did not pass its independent checks.', 'the radius range was measured, but too few repeated points were read for the angle correction this disc needs'],
  ['not an ISO in iso/'],
  ['a verified blank disc is required'],
  ['This drive is in use by another window or command'],
  ['Cannot force stop while disc writes are active or possible'],
  ['unknown drive'],
  ['write interrupted', 'Stopped: the burn did not finish'],
  ['reads keep failing with medium errors (3/11/00)', 'reads are far slower than expected'],
  ['--avoid-mm leaves no readable geo ranges longer than 64 sectors', 'invalid avoid_mm'],
  ['no preset of 2000000 sectors fits 24–56 mm', 'fit range is outside the full capacity; check the range and sectors. No preset written.'],
  ['Zone 0.72 (LBA 1729124): no period found'],
  ['photos must be a nonempty list of photo ids', 'choose each photo only once'],
  ['invalid disc_id'],
  ['JPEG, PNG, HEIC or WebP required', 'unreadable_image'],
  ['this photo was already sent', 'duplicate_photo'],
  ['invalid or expired photo token', 'a photo belongs to another burn', 'invalid saved burn selection'],
  ['click the outermost ring at least five times', 'click outside the photo'],
  ['the registration changed; reopen manual alignment', "this reading cannot be used: read a candidate that comes out 'ok' with the rings locked"],
  ['rings_mm must be increasing radii in 25.5..58 mm, more than 2 mm apart'],
  ['invalid work name', '作品名称无效'],
  ['invalid discdesign document', 'ZIP or discdesign JSON required'],
  ['work not found', 'no measurement linked to this burn'],
  ['work id already exists'],
  ['ambiguous standalone DVD/BD preset; pass --media dvd or --media bd', 'cannot identify media; use a catalog or --media', 'media must be cd, dvd or bd'],
  ['preset file must be UTF-8 text <= 2 MiB', 'invalid JSON: Expecting value: line 1 column 1 (char 0)', 'unsupported schemaVersion; expected 2, 3 or 4'],
  ['radii must satisfy 0 < innerRadiusMm < outerRadiusMm', 'conflicting sector fields'],
  ['selection contains a refused preset'],
  ['Template export: sectors exceed this batch capacity'],
  ['invalid template request', 'template geometry must be a file inside the workspace'],
  ['invalid Host', 'invalid session token', 'cross-site request refused'],
  ['Failed to fetch', 'service is closing'],
  ['measurement_running'],
  ['no disc is ready in the drive', 'the disc in the drive is blank, not a measurement disc'],
  ['Capacity mismatch: reported end LBA 287 is out of range (5/21/00). The disc is not closed and only its first 288 sectors were recorded: burning probably stopped partway. Burn the disc again; it cannot be measured.',
    'This disc has only the beginning recorded (288 sectors, about 1 MB). Burning probably stopped partway; it cannot be used for measurement. Replace it with a blank disc and burn again.'],
  ['Capacity mismatch: reported end LBA 287 is out of range (5/21/00). Re-read this same disc after closing other drive software, or try another drive; do not measure geometry until the recorded length agrees.'],
  ['recordable capacity is unknown; give --sectors with the blank disc\'s whole capacity'],
  ['the timing measurement was not usable (too_noisy)'],
  ['the disc is a cd disc, not dvd', "the disc's maker code is A, not B"],
  ['the preset was not written'],
];

assert.equal(samples.length, errorRules.length);
for (const [index, group] of samples.entries()) {
  const [,zh,en,nextZh,nextEn,trouble] = errorRules[index];
  for (const detail of group) {
    test(detail, () => {
      assert.match(zh, /[\u3400-\u9fff]/);
      assert.match(nextZh, /[\u3400-\u9fff]/);
      assert.match(en, /[a-z]/i);
      assert.match(nextEn, /[a-z]/i);
      assert.deepEqual(explain(new Error(detail), 'zh'), {text:zh,next:nextZh,detail,...(trouble && {trouble})});
      assert.deepEqual(explain(detail, 'en'), {text:en,next:nextEn,detail,...(trouble && {trouble})});
    });
  }
}

test('unknown diagnostics stay verbatim and the notice escapes core output', () => {
  const detail = '  surprise: <img src=x onerror="alert(1)">\n  more output';
  for (const lang of ['zh','en']) {
    const notice = explain({status:409,message:detail}, lang);
    assert.equal(notice.detail,detail);
    assert.equal(notice.text,lang === 'zh' ? '这一步没能完成。' : 'The operation could not be completed.');
    assert.ok(notice.next);
    assert.match(errorHTML(notice,lang),/&lt;img/);
    assert.doesNotMatch(errorHTML(notice,lang),/<img/);
  }
});

test('bilingual messages retain both halves as detail and select the visible language', () => {
  const detail = '镜像缺少当前文件的自检通过记录。请重新生成镜像。 / The image has no current passing self-check. Make it again.';
  assert.equal(explain(detail,'zh').text,detail.split(' / ')[0]);
  assert.equal(explain(detail,'en').text,detail.split(' / ')[1]);
  assert.equal(explain(detail,'zh').detail,detail);
  assert.equal(explain(detail,'en').detail,detail);
});

test('the status code and a structured burn gate retain diagnostics', () => {
  assert.equal(explain({code:'module_load_failed',message:'Could not load /home/design.js'},'en').next,'Refresh the page.');
  assert.equal(explain({code:'drive_busy',message:'Conflict'},'en').trouble,'web-drive-busy');
  const burnGate = {zh:'读不到盘。',en:'Cannot read the disc.',detail:'sense: 3/11/00'};
  assert.equal(explainBurnFailure({burnGate},'zh').text,burnGate.zh);
  assert.equal(explainBurnFailure({burnGate},'en').detail,burnGate.detail);
  assert.equal(explain({message:'Job failed (1).',original:'last log line'},'en').detail,'last log line');
  assert.equal(explain(undefined,'zh').detail,'服务没有返回更多信息。');
  const unknownBurn = explainBurnFailure({message:'unknown sense'},'en',{started:true,readBack:true});
  assert.match(unknownBurn.next,/Re-read this disc/);
  assert.equal(unknownBurn.detail,'unknown sense');
});
