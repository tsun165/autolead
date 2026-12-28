// Giả lập ImportJob theo yêu cầu mock
let currentJob = null;

const createMockJob = () => ({
  import_id: Date.now(),
  filename: 'import_khach_10.xlsx',
  status: 'preview',
  header_row: 5,
  columns: [
    { header: 'Họ và tên', field: 'full_name', matched: true },
    { header: 'Zalo / Facebook', field: 'zalo_messenger', matched: true },
    { header: 'STT', field: 'skip', matched: true },
    { header: 'Biển số xe cũ', field: null, matched: false }
  ],
  rows: [
    { row_no: 6, state: 'ok', name: 'Nguyễn Văn An', contact: 'SĐT ···123', models: ['VF 8'], warnings: [], lead_id: null, score_change: null, error: null },
    { row_no: 7, state: 'ok', name: 'Trần Thị Bình', contact: 'Zalo ···456', models: ['VF 5'], warnings: ['Thêm số 0 đầu SĐT'], lead_id: null, score_change: null, error: null },
    { row_no: 8, state: 'ok', name: 'Lê Hoàng Long', contact: 'SĐT ···003', models: ['VF 3'], warnings: [], lead_id: null, score_change: null, error: null },
    { row_no: 9, state: 'ok', name: 'Phạm Minh Đức', contact: 'Messenger', models: ['VF 7'], warnings: [], lead_id: null, score_change: null, error: null },
    { row_no: 10, state: 'ok', name: 'Hoàng Thu Hà', contact: 'SĐT ···555', models: ['VF 6'], warnings: [], lead_id: null, score_change: null, error: null },
    { row_no: 11, state: 'ok', name: 'Vũ Đức Thắng', contact: 'SĐT ···666', models: ['VF 9'], warnings: [], lead_id: null, score_change: null, error: null },
    { row_no: 12, state: 'ok', name: 'Đỗ Quang Vinh', contact: 'SĐT ···777', models: ['VF 5'], warnings: [], lead_id: null, score_change: null, error: null },
    { row_no: 13, state: 'ok', name: 'Bùi Thanh Mai', contact: 'Zalo ···888', models: ['VF 3'], warnings: [], lead_id: null, score_change: null, error: null },
    { row_no: 14, state: 'ok', name: 'Ngô Văn Tú', contact: 'SĐT ···999', models: ['VF 8'], warnings: [], lead_id: null, score_change: null, error: null },
    { row_no: 15, state: 'ok', name: 'Đặng Thị Lan', contact: 'SĐT ···000', models: ['VF e34'], warnings: [], lead_id: null, score_change: null, error: null }
  ],
  questions: [
    {
      id: 'col:Biển số xe cũ',
      kind: 'column',
      text: 'Cột “Biển số xe cũ” không khớp trường nào.',
      options: [{ value: 'extra', label: 'Đưa vào ghi chú' }, { value: 'skip', label: 'Bỏ qua' }],
      answer: null
    },
    {
      id: 'name:LeHoangLong',
      kind: 'name',
      text: 'Lê Hoàng Long gọi là?',
      options: [{ value: 'anh Long', label: 'Anh Long' }, { value: 'chị Long', label: 'Chị Long' }],
      answer: null
    }
  ],
  counts: { total: 10, ok: 10, duplicate: 0, invalid: 0, done: 0, failed: 0 },
  tiers: null,
  error: null
});

const delay = (ms) => new Promise(resolve => setTimeout(resolve, ms));

export const mockUploadImport = async (file) => {
  await delay(1000);
  currentJob = createMockJob();
  return { ...currentJob };
};

export const mockUpdateImport = async (id, data) => {
  await delay(300);
  if (!currentJob) throw new Error('Not found');
  if (data.answers) {
    Object.entries(data.answers).forEach(([qId, ans]) => {
      const q = currentJob.questions.find(q => q.id === qId);
      if (q) q.answer = ans;
    });
  }
  if (data.mapping) {
    Object.entries(data.mapping).forEach(([header, field]) => {
      const col = currentJob.columns.find(c => c.header === header);
      if (col) col.field = field;
    });
  }
  return { ...currentJob };
};

let commitInterval = null;

export const mockCommitImport = async (id) => {
  await delay(500);
  if (!currentJob) throw new Error('Not found');
  if (currentJob.questions?.some(q => q.answer === null)) {
    throw new Error('Chưa trả lời hết câu hỏi (questions_open)');
  }
  
  currentJob.status = 'running';
  
  // Nút ẩn thử nhánh failed: nếu có localStorage flag 'mock_fail' = true
  let failAt = 0;
  try {
    if (localStorage.getItem('mock_fail') === 'true') {
      failAt = 4; // Fail sau 4 dòng
    }
  } catch (e) {}

  if (commitInterval) clearInterval(commitInterval);
  
  commitInterval = setInterval(() => {
    if (!currentJob || currentJob.status !== 'running') {
      clearInterval(commitInterval);
      return;
    }
    
    const pendingRows = currentJob.rows.filter(r => r.state === 'ok');
    if (pendingRows.length === 0) {
      currentJob.status = 'done';
      currentJob.tiers = { hot: 3, warm: 4, cold: 3 };
      clearInterval(commitInterval);
      return;
    }
    
    const row = pendingRows[0];
    
    if (failAt > 0 && currentJob.counts.done >= failAt) {
      currentJob.status = 'failed';
      currentJob.error = 'Server khởi động lại giữa chừng (mock error)';
      // Clear flag after failing once so "Nạp tiếp" will succeed
      try { localStorage.setItem('mock_fail', 'false'); } catch (e) {}
      clearInterval(commitInterval);
      return;
    }

    row.state = 'done';
    row.lead_id = 100 + currentJob.counts.done;
    const tiers = ['hot', 'warm', 'cold'];
    row.score_change = { old: null, new: 50 + Math.floor(Math.random() * 40), tier: tiers[currentJob.counts.done % 3] };
    
    currentJob.counts.ok--;
    currentJob.counts.done++;
  }, 1000);
  
  return { ...currentJob };
};

export const mockGetImport = async (id) => {
  if (!currentJob) throw new Error('Not found');
  return { ...currentJob };
};

export const mockUndoImport = async (id) => {
  await delay(500);
  if (!currentJob) throw new Error('Not found');
  currentJob.status = 'undone';
  return { ...currentJob };
};
