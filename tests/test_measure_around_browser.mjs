// A measurement disc with a few unreadable spots is measured as it is: the button beside "Read this disc again".
process.argv.push('--around');
await import('./test_reread_browser.mjs');
