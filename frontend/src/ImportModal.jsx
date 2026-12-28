import React, { useState, useEffect, useRef } from 'react';
import { X, UploadCloud, AlertCircle, CheckCircle2, AlertTriangle, Loader2, ChevronDown, ChevronUp } from 'lucide-react';
import { uploadImport, updateImport, commitImport, getImport, undoImport } from './api';

const FIELD_OPTIONS = [
  { value: 'full_name', label: 'Họ và tên' },
  { value: 'phone', label: 'Số điện thoại' },
  { value: 'zalo', label: 'Zalo' },
  { value: 'messenger', label: 'Messenger' },
  { value: 'zalo_messenger', label: 'Zalo / Messenger (tự tách)' },
  { value: 'province', label: 'Tỉnh/Thành phố' },
  { value: 'models', label: 'Mẫu xe' },
  { value: 'version_color', label: 'Phiên bản / Màu' },
  { value: 'payment', label: 'Hình thức mua' },
  { value: 'expected_purchase', label: 'Dự kiến mua' },
  { value: 'status_text', label: 'Trạng thái' },
  { value: 'last_contact_date', label: 'Ngày liên hệ' },
  { value: 'last_contact_result', label: 'Kết quả' },
  { value: 'notes', label: 'Ghi chú' },
  { value: 'extra', label: 'Đưa vào ghi chú' },
  { value: 'skip', label: 'Bỏ qua' }
];

export default function ImportModal({ onClose, onDone, openLeadDetail }) {
  const [job, setJob] = useState(null);
  const [isLoading, setIsLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState('');
  const [showMapping, setShowMapping] = useState(false);
  const fileInputRef = useRef(null);

  useEffect(() => {
    let interval;
    if (job && job.status === 'running') {
      interval = setInterval(async () => {
        try {
          const updated = await getImport(job.import_id);
          setJob(updated);
        } catch (err) {
          console.error(err);
        }
      }, 1000);
    }
    return () => clearInterval(interval);
  }, [job?.status, job?.import_id]);

  const handleFile = async (file) => {
    if (!file) return;
    setIsLoading(true);
    setErrorMsg('');
    try {
      const res = await uploadImport(file);
      setJob(res);
    } catch (err) {
      setErrorMsg(err.message);
    } finally {
      setIsLoading(false);
    }
  };

  const onDrop = (e) => {
    e.preventDefault();
    const file = e.dataTransfer.files[0];
    if (file) handleFile(file);
  };

  const handleAnswer = async (qId, value) => {
    try {
      const res = await updateImport(job.import_id, { answers: { [qId]: value } });
      setJob(res);
    } catch (err) {
      setErrorMsg(err.message);
    }
  };

  const handleMappingChange = async (header, field) => {
    try {
      const res = await updateImport(job.import_id, { mapping: { [header]: field } });
      setJob(res);
    } catch (err) {
      setErrorMsg(err.message);
    }
  };

  const handleCommit = async () => {
    try {
      const res = await commitImport(job.import_id);
      setJob(res);
    } catch (err) {
      setErrorMsg(err.message);
    }
  };

  const handleUndo = async () => {
    try {
      const res = await undoImport(job.import_id);
      setJob(res);
      onDone(res);
    } catch (err) {
      setErrorMsg(err.message);
    }
  };

  const handleClose = () => {
    if (job && (job.status === 'done' || job.status === 'undone' || job.status === 'failed')) {
      onDone(job);
    } else {
      onClose();
    }
  };

  const getStep = () => {
    if (!job) return 1;
    if (job.status === 'preview') {
      const hasOpenQuestions = job.questions?.some(q => q.answer === null);
      if (hasOpenQuestions || showMapping) return 2;
      return 3;
    }
    return 4; // running, done, failed, undone
  };

  const step = getStep();

  // Summary of what system auto-processed
  const getAutoSummary = () => {
    if (!job) return '';
    let parts = [];
    if (job.header_row) parts.push(`Đã tìm tiêu đề ở dòng ${job.header_row}`);
    const wCounts = {};
    job.rows.forEach(r => {
      r.warnings?.forEach(w => {
        wCounts[w] = (wCounts[w] || 0) + 1;
      });
    });
    Object.entries(wCounts).forEach(([w, c]) => {
      parts.push(`${w} (${c} dòng)`);
    });
    return parts.join(' · ');
  };

  const renderStep1 = () => (
    <div 
      className="border-2 border-dashed border-border rounded-xl p-10 flex flex-col items-center justify-center bg-surface/30 hover:bg-surface/50 transition-colors"
      onDragOver={(e) => e.preventDefault()}
      onDrop={onDrop}
    >
      <UploadCloud size={48} className="text-muted mb-4" />
      <div className="font-medium mb-1">Kéo thả file vào đây</div>
      <div className="text-sm text-muted mb-6">Hỗ trợ .xlsx, .csv (≤ 1 MB, ≤ 200 dòng)</div>
      <button 
        onClick={() => fileInputRef.current?.click()}
        className="px-4 py-2 bg-primary text-white rounded font-medium hover:bg-primary/90 transition-colors"
        disabled={isLoading}
      >
        {isLoading ? 'Đang tải...' : 'Chọn file'}
      </button>
      <input 
        type="file" 
        className="hidden" 
        ref={fileInputRef}
        accept=".xlsx, .csv"
        onChange={(e) => handleFile(e.target.files[0])}
      />
      {isLoading && <div className="mt-4 flex items-center gap-2 text-sm text-primary"><Loader2 className="animate-spin" size={16}/> Đang phân tích file…</div>}
    </div>
  );

  const renderQuestions = () => (
    <div className="space-y-4">
      <div className="text-sm text-muted bg-surface/50 p-3 rounded-lg border border-border">
        {getAutoSummary() || 'Đã phân tích file thành công.'}
      </div>
      
      {job.questions?.map(q => (
        <div key={q.id} className={`border border-border p-4 rounded-xl shadow-sm ${q.answer ? 'bg-surface/30' : 'bg-background'}`}>
          <div className="font-medium text-textMain mb-3">{q.text}</div>
          {q.answer ? (
            <div className="text-sm text-muted flex items-center gap-2">
              <CheckCircle2 size={16} className="text-pastel-greenText" />
              Đã chọn: {q.options?.find(o => o.value === q.answer)?.label || q.answer}
            </div>
          ) : (
            <div className="flex gap-2 flex-wrap">
              {q.options?.map(opt => (
                <button 
                  key={opt.value}
                  onClick={() => handleAnswer(q.id, opt.value)}
                  className="px-3 py-1.5 border border-border rounded text-sm hover:bg-surface transition-colors"
                >
                  {opt.label}
                </button>
              ))}
            </div>
          )}
        </div>
      ))}

      <div className="pt-2">
        <button 
          onClick={() => setShowMapping(!showMapping)}
          className="text-sm text-primary hover:underline font-medium flex items-center gap-1"
        >
          {showMapping ? 'Đóng ghép cột' : 'Xem ghép cột'}
          {showMapping ? <ChevronUp size={16}/> : <ChevronDown size={16}/>}
        </button>
      </div>

      {showMapping && (
        <div className="border border-border rounded-xl overflow-hidden bg-background">
          <table className="w-full text-sm text-left">
            <thead className="bg-surface/50 border-b border-border text-xs uppercase tracking-wider text-muted">
              <tr>
                <th className="px-4 py-2 font-medium">Cột trong file</th>
                <th className="px-4 py-2 font-medium">Trường AutoLead</th>
              </tr>
            </thead>
            <tbody>
              {job.columns?.map(col => (
                <tr key={col.header} className="border-b border-border/50 last:border-0">
                  <td className="px-4 py-2 font-medium">{col.header}</td>
                  <td className="px-4 py-2">
                    <select 
                      value={col.field || ''}
                      onChange={(e) => handleMappingChange(col.header, e.target.value)}
                      className="border border-border rounded px-2 py-1 text-sm bg-background w-full max-w-[250px] focus:outline-none focus:border-primary"
                    >
                      <option value="" disabled>-- Chọn trường --</option>
                      {FIELD_OPTIONS.map(opt => (
                        <option key={opt.value} value={opt.value}>{opt.label}</option>
                      ))}
                    </select>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {job.questions?.every(q => q.answer) && !showMapping && (
        <div className="flex justify-end mt-4">
          <button 
            onClick={() => setJob({...job})} // trigger re-render to move to step 3 implicitly
            className="px-4 py-2 bg-primary text-white rounded font-medium hover:bg-primary/90"
          >
            Tiếp tục
          </button>
        </div>
      )}
    </div>
  );

  const renderPreview = () => {
    const hasOpenQuestions = job.questions?.some(q => q.answer === null);
    
    return (
      <div className="flex flex-col h-full max-h-[60vh]">
        <div className="mb-4 flex items-center justify-between">
          <div className="font-medium flex items-center gap-2">
            <span>{job.counts.ok + (job.counts.merge || 0) + job.counts.failed + job.counts.done} dòng sẽ nạp</span>
            <span className="text-muted">·</span>
            <span className="text-yellow-600 dark:text-yellow-400">{job.counts.duplicate} trùng</span>
            <span className="text-muted">·</span>
            <span className="text-red-600 dark:text-red-400">{job.counts.invalid} lỗi</span>
          </div>
          {job.questions?.length > 0 && (
            <button 
              onClick={() => setShowMapping(true)} // Or some way to go back to questions
              className="text-sm text-primary hover:underline"
            >
              Quay lại câu hỏi
            </button>
          )}
        </div>

        <div className="flex-1 overflow-auto border border-border rounded-xl bg-background">
          <table className="w-full text-sm text-left whitespace-nowrap">
            <thead className="bg-surface/50 border-b border-border text-xs uppercase tracking-wider text-muted sticky top-0 z-10">
              <tr>
                <th className="px-3 py-2 font-medium w-12 text-center">#</th>
                <th className="px-3 py-2 font-medium">Trạng thái</th>
                <th className="px-3 py-2 font-medium">Khách hàng</th>
                <th className="px-3 py-2 font-medium">Kênh</th>
                <th className="px-3 py-2 font-medium">Mẫu xe</th>
                <th className="px-3 py-2 font-medium w-10"></th>
              </tr>
            </thead>
            <tbody>
              {job.rows?.map((row, idx) => (
                <tr key={idx} className="border-b border-border/50 last:border-0 hover:bg-surface/30">
                  <td className="px-3 py-2 text-center text-muted">{row.row_no}</td>
                  <td className="px-3 py-2">
                    {row.state === 'ok' && <span className="text-pastel-greenText bg-pastel-green px-2 py-0.5 rounded text-xs font-medium">OK</span>}
                    {row.state === 'merge' && <span className="text-primary bg-primary/10 px-2 py-0.5 rounded text-xs font-medium">Gộp vào #{row.lead_id}</span>}
                    {row.state === 'duplicate' &&<span className="text-yellow-700 bg-yellow-100 dark:bg-yellow-900/30 dark:text-yellow-400 px-2 py-0.5 rounded text-xs font-medium">Trùng SĐT — bỏ qua</span>}
                    {row.state === 'invalid' && <span className="text-pastel-redText bg-pastel-red px-2 py-0.5 rounded text-xs font-medium">Lỗi</span>}
                  </td>
                  <td className="px-3 py-2 font-medium">{row.name || '—'}</td>
                  <td className="px-3 py-2 text-muted">{row.contact || '—'}</td>
                  <td className="px-3 py-2">{row.models?.join(', ') || '—'}</td>
                  <td className="px-3 py-2">
                    {row.warnings?.length > 0 && (
                      <div className="relative group inline-block">
                        <AlertTriangle size={16} className="text-yellow-500" />
                        <div className="absolute right-0 bottom-full mb-1 hidden group-hover:block w-48 p-2 bg-textMain text-background text-xs rounded shadow-lg z-20 whitespace-normal">
                          {row.warnings.join(' · ')}
                        </div>
                      </div>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        <div className="mt-4 flex justify-end gap-3">
          <button onClick={handleClose} className="px-4 py-2 border border-border rounded text-sm hover:bg-surface font-medium">Huỷ</button>
          <button 
            onClick={handleCommit}
            disabled={hasOpenQuestions || job.counts.ok + (job.counts.merge || 0) === 0}
            className="px-4 py-2 bg-primary text-white rounded text-sm font-medium hover:bg-primary/90 disabled:opacity-50"
          >
            Nạp {job.counts.ok + (job.counts.merge || 0)} khách
          </button>
        </div>
      </div>
    );
  };

  const renderRunningOrDone = () => {
    const isRunning = job.status === 'running';
    const isFailed = job.status === 'failed';
    const isDone = job.status === 'done' || job.status === 'undone';
    const total = job.counts.ok + (job.counts.merge || 0) + job.counts.failed + job.counts.done;
    const progressText = `Đã nạp ${job.counts.done}/${total}`;
    
    return (
      <div className="flex flex-col h-full max-h-[60vh]">
        <div className="mb-4">
          <div className="font-medium flex items-center justify-between mb-2">
            <span className="flex items-center gap-2">
              {isRunning && <Loader2 size={16} className="animate-spin text-primary" />}
              {isFailed && <AlertCircle size={16} className="text-pastel-redText" />}
              {isDone && <CheckCircle2 size={16} className="text-pastel-greenText" />}
              {isFailed ? `${progressText} — Lỗi` : isDone ? (job.status === 'undone' ? 'Đã hoàn tác cả lô' : 'Đã nạp xong') : progressText}
            </span>
          </div>
          <div className="w-full bg-surface rounded-full h-1.5 overflow-hidden border border-border">
            <div 
              className={`h-full ${isFailed ? 'bg-pastel-redText' : 'bg-primary'} transition-all duration-300`} 
              style={{ width: `${total ? (job.counts.done / total) * 100 : 0}%` }}
            ></div>
          </div>
        </div>

        <div className="flex-1 overflow-auto border border-border rounded-xl bg-background">
          <table className="w-full text-sm text-left whitespace-nowrap">
            <thead className="bg-surface/50 border-b border-border text-xs uppercase tracking-wider text-muted sticky top-0 z-10">
              <tr>
                <th className="px-3 py-2 font-medium w-12 text-center">#</th>
                <th className="px-3 py-2 font-medium">Trạng thái</th>
                <th className="px-3 py-2 font-medium">Khách hàng</th>
                <th className="px-3 py-2 font-medium">Điểm</th>
              </tr>
            </thead>
            <tbody>
              {job.rows?.filter(r => r.state === 'done' || r.state === 'failed').map((row, idx) => (
                <tr key={idx} className="border-b border-border/50 last:border-0 hover:bg-surface/30">
                  <td className="px-3 py-2 text-center text-muted">{row.row_no}</td>
                  <td className="px-3 py-2">
                    {row.state === 'done' && <span className="text-pastel-greenText">Thành công</span>}
                    {row.state === 'failed' && <span className="text-pastel-redText" title={row.error}>Lỗi</span>}
                  </td>
                  <td className="px-3 py-2 font-medium">
                    {row.lead_id ? (
                      <button onClick={() => openLeadDetail(row.lead_id)} className="text-primary hover:underline font-medium">
                        {row.name}
                      </button>
                    ) : (row.name || '—')}
                  </td>
                  <td className="px-3 py-2">
                    {row.score_change ? (
                      <span className={`px-2 py-0.5 rounded text-xs font-medium border ${row.score_change.tier === 'hot' ? 'bg-pastel-red text-pastel-redText border-pastel-redText/30' : row.score_change.tier === 'warm' ? 'bg-pastel-yellow text-pastel-yellowText border-pastel-yellowText/30' : 'bg-pastel-blue text-pastel-blueText border-pastel-blueText/30'}`}>
                        {row.score_change.new} {row.score_change.tier.toUpperCase()}
                      </span>
                    ) : '—'}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        <div className="mt-4 flex justify-between items-center">
          {isFailed && job.error && <div className="text-sm text-pastel-redText truncate max-w-sm" title={job.error}>{job.error}</div>}
          <div className="flex gap-3 ml-auto">
            {isFailed && (
              <button onClick={handleCommit} className="px-4 py-2 bg-primary text-white rounded text-sm font-medium hover:bg-primary/90">
                Nạp tiếp
              </button>
            )}
            {isDone && job.status !== 'undone' && (
              <button onClick={handleUndo} className="px-4 py-2 border border-border rounded text-sm hover:bg-surface font-medium text-pastel-redText hover:text-pastel-redText/80 transition-colors">
                Hoàn tác cả lô
              </button>
            )}
            {(isDone || isFailed) && (
              <button onClick={handleClose} className="px-4 py-2 border border-border rounded text-sm hover:bg-surface font-medium">
                Đóng
              </button>
            )}
          </div>
        </div>
      </div>
    );
  };

  return (
    <div className="fixed inset-0 z-[100] flex items-center justify-center bg-black/40 backdrop-blur-sm p-4">
      <div className="bg-background rounded-2xl shadow-xl w-full max-w-[800px] flex flex-col max-h-[90vh]">
        <div className="px-6 py-4 border-b border-border flex justify-between items-center">
          <h2 className="text-lg font-bold">Nạp bảng tính</h2>
          <button onClick={handleClose} className="text-muted hover:text-textMain transition-colors">
            <X size={20} />
          </button>
        </div>
        
        <div className="p-6 overflow-y-auto">
          {errorMsg && (
            <div className="mb-4 p-3 bg-pastel-red rounded-lg text-sm text-pastel-redText flex items-start gap-2">
              <AlertCircle size={16} className="mt-0.5 shrink-0" />
              <span>{errorMsg}</span>
            </div>
          )}

          {step === 1 && renderStep1()}
          {step === 2 && renderQuestions()}
          {step === 3 && renderPreview()}
          {step === 4 && renderRunningOrDone()}
        </div>
      </div>
    </div>
  );
}
