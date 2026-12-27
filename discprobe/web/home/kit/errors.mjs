// Match messages from the bundled core and older supported cores. Keep the
// received message intact for Details, including any values and file names.
export const errorRules = [
  [/^module_load_failed$/, '页面文件没加载出来。', 'A page file could not be loaded.',
    '刷新一下页面。', 'Refresh the page.'],
  [/^disk_full$|Not enough disk space/i, '目标磁盘空间不足。', 'Not enough disk space on the target drive.',
    '清理 iso/ 里旧的刻录文件，或把输出改到有足够空间的磁盘。', 'Remove old burn files from iso/ or choose a drive with enough free space.'],
  [/^permission_denied$|Permission denied for this path/i, '没有权限访问此路径。', 'Permission denied for this path.',
    '检查详情里的路径和权限。如果是输出文件，请改用可写的文件夹。', 'Check the path and permissions in Details. For an output file, choose a writable folder.'],
  [/^file_in_use$|The file is in use/i, '文件正被占用。', 'The file is in use.',
    '关闭占用文件的程序，或等杀毒扫描结束后再试。', 'Close the program using the file or wait for the antivirus scan to finish, then try again.'],
  [/^path_not_found$|This path was not found/i, '找不到此路径。', 'This path was not found.',
    '检查详情里的路径，重新选择文件或文件夹。', 'Check the path in Details and select the file or folder again.'],
  [/^command_line_too_long$|The job command line is too long/i, '任务命令行太长。', 'The job command line is too long.',
    '把工作文件移到更短的路径，再重试。', 'Move the work files to a shorter path and try again.'],
  [/^job_start_failed$|Could not start the job process/i, '无法启动任务进程。', 'Could not start the job process.',
    '查看详情，确认核心程序仍在原处并有权限运行。', 'Open Details and check that the core executable is still in place and can run.'],
  [/^job_io_failed$|Job file I\/O failed\./i, '任务文件读写失败。', 'Job file I/O failed.',
    '查看详情里的系统报错和路径，再处理文件问题。', 'Open Details for the system error and path before retrying.'],
  [/invalid effect|unknown effect/i, '特效设置无效。', 'The effect settings are invalid.',
    '重新选择特效，检查起点和终点是否在 0–150 mm。', 'Choose the effect again and check that its start and end are within 0–150 mm.'],
  [/at most 256 selections and 1024 assignments/i, '选区或填充太多。', 'The design has too many selections or fills.',
    '删除不用的选区或填充，每件作品最多 256 个选区、1024 条填充。', 'Remove unused selections or fills. A work can have up to 256 selections and 1024 fills.'],
  [/at most 16 layers and 256 materials/i, '图层或材质太多。', 'The design has too many layers or materials.',
    '删掉不用的图层或材质，保留最多 16 个图层和 256 种材质。', 'Keep up to 16 layers and 256 materials. Remove any you do not use.'],
  [/size\/pitch out of range/i, '图案间距或线宽超出范围。', 'The pattern spacing or line width is out of range.',
    '间距最多 50 mm，线宽要大于 0 且不超过间距的一半。', 'Use spacing up to 50 mm and a line width greater than zero and at most half the spacing.'],
  [/angle out of range/i, '图案角度超出范围。', 'The pattern angle is out of range.',
    '把角度改到一圈以内，再应用填充。', 'Enter an angle within one turn and apply the fill again.'],
  [/invalid layer transform|invalid layer height/i, '图层的位置或尺寸无效。', 'A layer has an invalid position or size.',
    '检查图层的位置和尺寸，或重新加入原图。', 'Check the layer position and size, or add the original image again.'],
  [/\bmask (?:grid|bits|dimensions)\b|unknown selection tool/i, '作品里的选区无法读取。', 'A selection in this design could not be read.',
    '删掉有问题的选区，再重新框选并填充。', 'Remove the affected selection, then select the area and apply the fill again.'],
  [/unknown assignment target|duplicate layer or selection id|choose material, pattern, effect or colour/i,
    '有填充找不到对应的图层或选区，或设置不完整。', 'A fill has an invalid target or incomplete settings.',
    '删除有问题的填充，重新选中图层或选区再填充。', 'Remove the affected fill, select its layer or area again, and reapply it.'],
  [/duplicate material id|unknown material|supported hex byte texture|distinct known material IDs/i,
    '作品里有无法使用的材质。', 'The design contains an unusable material.',
    '重新选择填充的材质，或切换到黑白后再生成。', 'Choose the fill material again, or switch to black and white and make the file again.'],
  [/colour picture needs a phone|colour fill requires a DVD picture layer|colour fill needs ordered or nearest dithering/i,
    '彩色出图的设置还不齐。', 'The colour picture settings are incomplete.',
    '选择 DVD 图片图层，检查手机、拍摄高度和抖色设置。', 'Select a DVD picture layer and check the phone, shooting height, and dithering settings.'],
  [/missing from the active colour table|active colour table needs|vivid colour mapping requires|invalid colour print table/i,
    '当前色表不能用于这件作品。', 'The current colour table cannot be used for this work.',
    '重选色板和材质，或切换到黑白后再生成。', 'Choose the palette and materials again, or switch to black and white and make the file again.'],
  [/unknown shape|raster dimensions|SVG requires the page raster fallback|layer needs an RGBA raster|invalid native template layer|unsupported editor document/i,
    '作品里的图层读不出来。', 'A layer in this design could not be read.',
    '用当前版本重新加入原图或模板，再保存作品。', 'Add the original image or template again in the current version, then save the work.'],
  [/this action has no Blu-ray path|The check disc is for DVD only|photo requires cd or dvd media/i,
    '当前操作不支持这类盘。', 'This operation does not support this disc type.',
    '回到上一步，按盘种选择可用的流程。当前网页检查盘图案只支持 DVD。', 'Go back and choose a workflow for your disc type. The web check-disc target supports DVD.', 'web-disc-type'],
  [/EXTRAPOLATION|outside measured intervals|外推|invalid writable annulus/i,
    '图有一部分超出这批盘实测到的范围。', 'Part of the picture is outside the measured range for this batch.',
    '把图缩进实测环内，或把原测量盘放回光驱、把范围测宽。', 'Shrink the picture into the measured ring, or re-read the original measurement disc over a wider range.'],
  [/measured an audio track burned by DiscImageStudio/i,
    '这份 CD 测量来自音轨，和数据轨的起点不同。', 'This CD measurement used an audio track with a different starting point.',
    '选一份用数据盘做的测量，或用 CD 数据盘重新测量。', 'Select a data-disc measurement or measure again with a CD data disc.'],
  [/invalid titles/i, '光栅组里有不能用的图片名称。', 'A picture in the grating group has an invalid name.',
    '把图层名改短，开头用字母、数字或汉字，再生成。', 'Shorten the layer name and start it with a letter or number, then make the file again.'],
  [/No picture overlaps the writable ring|Invalid card dimensions|The measured ring must contain the 12 o’clock arrow/i,
    '光栅图案或方向箭头放不进可写环。', 'The grating picture or its direction arrow does not fit the writable ring.',
    '把图移进可写环，或换一份覆盖范围更宽的测量。', 'Move the picture into the writable ring or choose a measurement with wider coverage.'],
  [/unknown action|(?:action|argument) is not allowed|不允许的参数|not allowed for (?:this|the) action/i,
    '本机服务不支持这项请求。', 'The local service does not support this request.',
    '确认网页和核心来自同一版本，再重新打开网页。', 'Check that the page and core are from the same release, then reopen the page.'],
  [/job I\/O failed|任务文件读写失败|no space left on device|\[WinError 206\]|disk full/i,
    '本机服务无法启动任务或读写任务文件。', 'The local service could not start the job or read or write its files.',
    '检查磁盘空间和工作文件夹权限。使用很多实验材质时，减少材质后再试。', 'Check disk space and workspace permissions. If the design uses many experimental materials, try using fewer.'],
  [/invalid request size|无效的请求大小|request body ended early|request entity too large|payload too large/i,
    '本机服务没能收下这份数据。', 'The local service could not accept the data.',
    '确认文件传完了。文件太大时，换小一点的文件或减少图层后再试。', 'Check that the transfer completed. For a large file, try a smaller file or use fewer layers.'],
  [/files changed; review|confirm the files list before exporting|检查并确认随盘文件清单|files token/i,
    '随盘文件需要重新确认。', 'The disc files need to be confirmed again.',
    '回到随盘文件，重新检查清单并确认，再生成。', 'Return to Disc files, review and confirm the list again, then make the file.'],
  [/files do not fit|文件装不下|invalid Joliet filename|Use a local folder, without links or junctions|files margin must be/i,
    '随盘文件或摆放设置不符合这张盘的要求。', 'The disc files or their placement do not fit the disc requirements.',
    '展开详情看具体项目，再改文件名、减少文件，或调整摆放。内圈余量用 0。', 'Open Details for the affected item. Rename or remove files, or adjust placement. Use a margin of 0 for inner placement.'],
  [/invalid write speed/i, '选的刻录速度不能用。', 'The selected burn speed cannot be used.',
    '改用默认速度，或在光驱提供的列表里选较低的速度，再确认。', 'Use the default speed or pick a lower speed from the drive list and confirm again.'],
  [/valid burn token required|burn token does not match|^disc_changed$/i,
    '刻录确认已失效，或光驱里的盘变了。', 'The burn confirmation expired or the disc in the drive changed.',
    '重新检查光盘和刻录文件，再滑动确认。', 'Check the disc and burn file again, then slide to confirm.'],
  [/^iso_cleaned$|The ISO was cleared|The ISO file is missing\. Rebuild it|ISO 文件已清理|ISO 文件已不在/i,
    '这份镜像已清理，可以重新生成。', 'This image was cleared and can be made again.',
    '在“往期作品”打开这件作品，在刻过的盘里点“重新生成”。', 'In Past works, open this work and choose “Make it again” under Discs burned.'],
  [/An image already exists at that path|这个位置已经有一份镜像/i,
    '原来的位置已经有另一份镜像。', 'Another image is already in its place.',
    '把 iso/ 里的那份移走或改名，再重新生成。', 'Move or rename the one in iso/, then make this one again.'],
  [/Rebuild saved images on the computer running|请在运行 disc-probe 的电脑上重做镜像/i,
    '重新生成要在运行 disc-probe 的电脑上做。', 'Images can only be made again on the computer running disc-probe.',
    '在那台电脑上打开这件作品。', 'Open this work on that computer.'],
  [/^iso_recipe_unavailable$|saved image recipe|Choose a saved image record|镜像配方|选择一条已保存的镜像记录/i,
    '这份镜像没法照原样重做：做它用的文件缺了或变了。', 'This image cannot be made again as it was: a file it needs is missing or has changed.',
    '打开作品，重新做一份刻录文件。', 'Open the work and make a new burn file.'],
  [/--geo latest[:：].*(?:angle correction|角度修正)|angle correction did not pass its independent checks|time for the angle correction ran out|too few repeated points were read for the angle correction|角度修正没有通过独立检查|角度修正读到的重复测点太少|角度修正的时间/i,
    '最近一次测量的角度修正没通过检查，没有用它刻图。', 'The angle correction of the latest measurement did not pass its checks, so it was not used.',
    '把原来的测量盘放回同一台光驱，在盘库里接着测。是哪两次测量，见详情。', 'Put the measurement disc back in the same drive and continue from the disc library. Details name the measurements.'],
  [/not an ISO in iso\/|no such ISO|missing.*(?:self.check|verification).*image|镜像缺少当前文件的自检/i,
    '找不到可以刻录的镜像，或镜像没有通过自检。', 'The burn image is missing or has no valid self-check.',
    '回到预览，重新生成刻录文件。', 'Return to Preview and make the burn file again.'],
  [/verified blank disc is required|disc is not blank/i, '这张盘还不能写入。', 'This disc is not ready to write.',
    '放入同批空白盘，再检查光驱里的盘。', 'Insert a blank disc from the same batch and check the drive again.'],
  [/^drive_busy$|This drive is in use by another window or command|这台光驱正在被另一个窗口或命令使用/i,
    '这台光驱正在被另一个窗口或命令使用。', 'Another window or command is using this drive.',
    '等当前操作结束，再检查光盘。', 'Wait for the current operation to finish, then check the disc.', 'web-drive-busy'],
  [/Cannot force stop while disc writes|Wait for the current tasks to finish|^tasks_running$/i,
    '本机还有任务在运行。', 'The local service still has tasks running.',
    '等任务结束后再退出。', 'Wait for the tasks to finish, then use Quit.', 'web-stop-busy'],
  [/unknown drive|no optical drive|no usable optical drive/i, '本机服务找不到光驱。', 'The local service could not find the drive.',
    '检查光驱连接，回到光驱列表重新检测。', 'Check the drive connection and scan for drives again.'],
  [/write interrupted|the burn did not finish|close failed|read.back failed|(?:burn|write) failed/i,
    '这次刻录或刻后检查没有完成。', 'The burn or its read-back did not finish.',
    '先查看刻录报告并重新检查这张盘，再决定是否换盘。', 'Check the burn report and inspect this disc before deciding whether to use another.'],
  [/reads keep failing with medium errors|reads are far slower than expected|failed to read LBA/i,
    '光驱没能稳定读出这段盘面。', 'The drive could not read this part of the disc reliably.',
    '把原盘放回同一台光驱，降低读速再试。', 'Put the original disc in the same drive and try a lower read speed.', 'unreadable-after-burn'],
  [/--avoid-mm leaves no readable geo ranges|invalid avoid_mm/i,
    '跳过这些半径后，剩下的可测范围太短。', 'The remaining range is too short after skipping those radii.',
    '把原测量盘放回同一台光驱，改用普通续测或重测。', 'Put the original measurement disc in the same drive and resume or measure again without these exclusions.'],
  [/no preset of .* sectors fits|fit range is outside the full capacity|geo export needs --sectors/i,
    '填写的整盘容量与实测范围对不上。', 'The entered disc capacity does not match the measured range.',
    '检查同批空白盘的总扇区数，再用这个数保存预设。', 'Check the total sector count of a blank disc from the same batch and use it to save the preset.'],
  [/no period found|no clear period|Spindle did not reach a steady speed/i,
    '这次测量没读到稳定的转速。', 'The drive did not give a steady rotation reading.',
    '先换一个光驱支持的读速，再用原测量盘测一次。', 'Try another read speed supported by the drive, using the original measurement disc.', 'timing-no-period'],
  [/photos must be a nonempty list of photo ids|at least one photo is required|choose each photo only once/i,
    '照片数量或选择有问题。', 'The photo count or selection is invalid.',
    '选 1–100 张这次拍的照片，每张只选一次，再读取。', 'Select 1–100 photos from this session, each only once, then read them again.'],
  [/invalid disc_id|Enter a disc number of 1 to 40 characters/i, '这张盘的编号不能用。', 'This disc number cannot be used.',
    '填写 1–40 个可见字符，开头别用短横线。', 'Enter 1–40 visible characters and avoid a leading hyphen.', 'photo-target-id'],
  [/JPEG, PNG, HEIC or WebP required|unreadable_image|cannot identify image file/i,
    '这张照片打不开。', 'This photo could not be opened.',
    '重新拍照，或从相册导出 JPEG 后再发。', 'Retake the photo or export a JPEG from Photos and send it again.', 'photo-unreadable'],
  [/duplicate_photo|already uploaded|this photo was already sent|identical photo/i, '这张照片已经加过了。', 'This photo has already been added.',
    '转动盘，拍一张不同角度的照片。', 'Turn the disc and take a photo from a different angle.', 'photo-duplicate'],
  [/invalid or expired photo token|photo token belongs to another run|a photo belongs to another burn|invalid saved burn selection|photo not found/i,
    '当前拍照页面找不到这张照片或对应的刻录记录。', 'This photo or its burn record is unavailable in the current photo session.',
    '回到电脑上的拍照页，确认选的是这张盘，重新扫码或上传。', 'On the computer, select the matching disc in the photo page, then scan again or re-upload.'],
  [/click the outermost ring at least five times|click outside the photo|invalid click/i,
    '手动对齐的选点不合要求。', 'The points for manual alignment are invalid.',
    '在照片最外一圈上分散点 5–64 处，再标盘心。', 'Mark 5–64 points spread around the outermost ring, then mark the centre.'],
  [/the registration changed|the measurement changed; read the photo again|invalid manual alignment arguments|manual sliders outside|invalid candidate|this reading cannot be used/i,
    '这次手动对齐结果不能保存。', 'This manual alignment could not be saved.',
    '重新打开手动对齐，锁住环线，再读取一张可以用的照片。', 'Reopen manual alignment, lock the rings, and read a photo that passes the check.'],
  [/rings_mm must be increasing radii/i, '用来读照片的圆环位置不合要求。', 'The ring positions used to read the photo are invalid.',
    '恢复标靶盘默认环线，再读取照片。', 'Restore the default target rings and read the photo again.'],
  [/invalid work name|作品名称无效/i, '作品名称无效。', 'The work name is invalid.',
    '填 1–256 个字符，去掉换行或制表符，再保存。', 'Use 1–256 characters and remove line breaks and tabs, then save again.'],
  [/invalid discdesign document|ZIP or discdesign JSON required|unsupported work bundle|invalid work archive/i,
    '这份文件打不开为作品。', 'This file could not be opened as a work.',
    '重新选择 .discdesign 文件或从作品库导出的 ZIP。', 'Select a .discdesign file or a ZIP exported from Past works.'],
  [/work not found|work route not found|saved measurement not found|no measurement linked to this burn/i,
    '找不到这件作品或它关联的测量。', 'The work or its linked measurement could not be found.',
    '刷新作品库，重新打开作品并核对测量记录。', 'Refresh Past works, reopen the work, and check its measurement.'],
  [/work (?:id )?already exists|already has a work|work has changed|another window changed this work/i, '作品库里已有这件作品，或它已被修改。', 'The work already exists in the library or has changed.',
    '刷新作品库后再保存，或另存一份副本。', 'Refresh Past works and save again, or save a copy.'],
  // A single DIS preset cannot say DVD or BD by itself (walk 3, #2): ask for the disc type, as presetio.js did before W10.
  [/ambiguous standalone DVD\/BD preset|cannot identify media|media must be cd, dvd or bd/i,
    '这份预设分不出是哪种盘。', 'This preset does not say which disc type it is for.',
    '在“单个预设的盘种”里选 DVD 或蓝光，再导入。', 'Choose DVD or Blu-ray under Standalone media, then import it again.'],
  [/preset file must be UTF-8 text|invalid JSON|unsupported schemaVersion|file must hold a preset object|legacy BD parameters document/i,
    '这份预设文件读不出来。', 'The preset file could not be read.',
    '用 DIS 重新导出目录或单条预设，保存为 UTF-8 JSON，再导入。', 'Export the catalogue or a single preset from DIS again as UTF-8 JSON, then import it.'],
  [/radii must satisfy|usableSectors must|pitch must be finite|BD needs outer|conflicting sector fields/i,
    '预设里的半径、容量或轨距不符合盘种要求。', 'The preset radius, capacity, or pitch does not fit the disc type.',
    '检查详情中的字段，在原工具修正预设后再导入。', 'Check the field named in Details, fix the preset in its original tool, and import again.'],
  [/selection contains a refused preset|selection contains repeated indexes|selection must contain preset indexes/i,
    '选中的预设无法一起导入。', 'The selected presets could not be imported together.',
    '只勾选通过检查的条目，每条选一次，再导入。', 'Select only entries that passed the check, once each, then import again.'],
  [/sectors exceed this batch capacity|^template_capacity$/i, '模板的扇区数超过这批盘的容量。', 'The template requests more sectors than this batch can hold.',
    '回到盘库刷新批次，选择与实测容量一致的记录，再下载模板。', 'Refresh the disc library, choose a record that matches the measured capacity, and download the template again.'],
  [/invalid template request|template geometry must be a file|invalid preset ID/i,
    '这份几何不能用来制作当前模板。', 'The selected geometry cannot make this template.',
    '在盘库选一个可用的实测批次，重新选择网格大小并下载。', 'Choose a usable measured batch in the disc library, select the grid size again, and download.'],
  [/invalid session token|local session token required|invalid Host|cross-origin request refused|cross-site request refused/i,
    '当前网页地址不能访问本机服务。', 'This page address cannot access the local service.',
    '在运行服务的电脑上打开终端打印的完整地址。', 'On the computer running the service, open the full address printed in the console.'],
  [/Failed to fetch|NetworkError|Load failed|Cannot reach the backend|连接不到后端|service is closing/i,
    '连接不到本机网页服务。', 'Cannot reach the local web service.',
    '确认服务还在运行，打开它打印的最新地址。', 'Check that the service is still running and open the latest address it printed.', 'web-offline'],
  [/^measurement_running$/i, '这批盘正在测量。', 'This batch is being measured.',
    '等测量结束后再改名或删除。', 'Wait for the measurement to finish before renaming or deleting it.'],
  [/no disc is ready in the drive|disc in the drive is blank, not a measurement disc/i,
    '光驱里没有可读的测量盘。', 'There is no readable measurement disc in the drive.',
    '放回原来刻好的测量盘，再检测。', 'Insert the original recorded measurement disc and check again.', 'blank-recorded-area'],
  [/burning probably stopped partway/i,
    '这张盘没刻完，不能用来测。', 'This disc was not burned to the end and cannot be measured.',
    '换一张同批空白盘，重新刻测量盘。可擦写盘擦除后重刻。', 'Burn the measurement disc again on a blank from the same batch. Erase a rewritable disc first.'],
  [/Capacity mismatch: /i,
    '光驱报的盘长度对不上，盘可能没刻完。', 'The drive reports a disc length that does not add up. The burn may not have finished.',
    '看盘底：几乎没变色就是没刻完，换空白盘重刻；整面都变色就弹出重放，再检测。', 'Look at the data side. Barely changed means the burn stopped early: burn a new blank. Fully changed: eject, reload, and check again.'],
  [/recordable capacity is unknown|--sectors must be a positive sector count/i,
    '还不知道这批盘的整盘容量。', 'The full capacity of this batch is unknown.',
    '检测同批空白盘，或手动填入它的总扇区数。', 'Check a blank from the same batch or enter its total sector count.'],
  [/measurement was not usable|geometry does not cover the default picture and preset radii/i,
    '这次测量结果不足以保存预设。', 'This measurement did not give enough usable geometry to save a preset.',
    '查看测量范围，把原测量盘放回光驱续测或重测。', 'Check the measured range and resume or repeat the measurement with the original disc.'],
  [/the disc is a \w+ disc, not|maker code is .+, not/i,
    '光驱里的盘和这次标定不匹配。', 'The disc in the drive does not match this calibration.',
    '展开详情核对盘种和批次，放回原测量盘再检测。', 'Check the disc type and batch in Details, then insert the original measurement disc and check again.'],
  [/the preset was not written|No preset was saved/i,
    '这次没有保存出预设。', 'The preset could not be saved.',
    '在测量结果页检查容量和工作文件夹，再点保存。', 'Check the capacity and workspace on the measurement results page, then save again.'],
];

// Search signatures in the offline guide. Some core versions use different
// wording for the same problem or return only an HTTP status and a code.
const troubleQuery = {
  'web-disc-type': 'check disc is for DVD only',
  'web-drive-busy': 'drive_busy',
  'web-stop-busy': 'Wait for the current tasks to finish',
  'unreadable-after-burn': 'cannot find a readable sector',
  'timing-no-period': 'no period found',
  'photo-target-id': 'unknown_disc',
  'photo-unreadable': 'unreadable_image',
  'photo-duplicate': 'duplicate_photo',
  'web-offline': 'Cannot reach the backend. Start the local webui service',
  'blank-recorded-area': 'blank media has nothing to read',
};

const escape = value => String(value).replace(/[&<>"']/g, c => ({
  '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;',
})[c]);

export function explain(error, lang, {fallback} = {}) {
  const en = lang === 'en';
  const detail = typeof error === 'string' ? error : error?.original || error?.message || error?.error || '';
  const diagnostic = error?.detail;
  const code = error?.code;
  const gate = error?.burnGate;
  const local = error?.display;
  const pair = detail.split(/\r?\n/)[0].split(' / ');
  const bilingual = pair.length === 2 && /[\u3400-\u9fff]/.test(pair[0]) && /[a-z]/i.test(pair[1]);
  const signature = detail.replace(/\x1b\[[0-?]*[ -\/]*[@-~]/g, '');
  const row = errorRules.find(([pattern]) => pattern.test(signature) || (code && pattern.test(code)));
  const gateText = gate?.[en ? 'en' : 'zh'];
  const text = local || gateText || (bilingual && pair[en ? 1 : 0])
    || row?.[en ? 2 : 1] || fallback?.text || (en ? 'The operation could not be completed.' : '这一步没能完成。');
  const next = gateText ? (en ? 'Check the disc again after following the message above.' : '按上面的提示处理后，重新检查光盘。')
    : row?.[en ? 4 : 3] || fallback?.next || (en ? 'Open Details to see the reason before trying again.' : '展开详情看原因，再按提示重试。');
  return {
    text, next,
    detail: [detail, diagnostic && !detail.includes(diagnostic) && diagnostic,
      gate?.detail && !detail.includes(gate.detail) && gate.detail !== diagnostic && gate.detail].filter(Boolean).join('\n')
      || [gate?.zh, gate?.en].filter(Boolean).join(' / ') || code
      || (en ? 'The service gave no further information.' : '服务没有返回更多信息。'),
    ...(row?.[5] && {trouble: row[5]}),
  };
}

export function errorHTML(notice, lang) {
  const en = lang === 'en';
  const help = notice.trouble
    ? ` <a class="sg-learn" href="#sg-trouble-sec" data-trouble="${escape(notice.trouble)}" data-query="${escape(troubleQuery[notice.trouble])}">${en ? 'Troubleshooting' : '排障'}</a>`
    : '';
  return `<span>${escape(notice.text)}</span><br><span>${escape(notice.next)}${help}</span>` +
    detailHTML(notice, lang);
}

export function detailHTML(notice, lang) {
  return `<details class="dp-error-detail"><summary>${lang === 'en' ? 'Details' : '详情'}</summary><span>${escape(notice.detail)}</span></details>`;
}

export function showError(element, notice, lang) {
  const previous = element.querySelector('.dp-error-detail');
  const template = element.ownerDocument.createElement('template');
  template.innerHTML = errorHTML(notice, lang);
  const details = template.content.querySelector('details');
  if (previous?.lastElementChild.textContent === notice.detail) details.open = previous.open;
  element.replaceChildren(template.content);
}

export function showNotice(element, value, lang) {
  if (value && typeof value === 'object') showError(element, value, lang);
  else element.textContent = value ?? '';
}

export function errorToast(element, value, lang, hide) {
  element.toggleAttribute('data-error-toast', typeof value === 'object');
  showNotice(element, value, lang);
  if (typeof value !== 'object') return true;
  const close = element.ownerDocument.createElement('button');
  close.type = 'button';
  close.className = 'sbtn';
  close.textContent = lang === 'en' ? 'Close' : '关闭';
  close.onclick = () => { hide(); element.replaceChildren(); element.removeAttribute('data-error-toast'); };
  element.querySelector('details').after(close);
  return false;
}
