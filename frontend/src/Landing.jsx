// Landing page before the login screen (ADR-044, wireframe mục 10). Static: no API call.

import { ArrowRight, Paperclip, Gauge, MessageSquare, History } from 'lucide-react';
import ThemeToggle from './ThemeToggle';
import logoSymbol from './assets/autolead-symbol.svg';

const CORE_VALUES = [
  {
    icon: Gauge,
    title: 'Quản trị khách cùng tri thức hãng',
    body: 'Toàn bộ khách trong một danh sách, xếp ưu tiên theo barem của hãng (bản demo dùng barem mẫu), mỗi lý do kèm minh chứng.',
  },
  {
    icon: MessageSquare,
    title: 'Tương tác hệ thống xu thế mới',
    body: 'Giao tiếp với hệ thống bằng ngôn ngữ tự nhiên qua khung chat. Agent bóc tách, nạp vào cơ sở dữ liệu có cấu trúc một cách tự động.',
  },
  {
    icon: History,
    title: 'Bảo toàn trí nhớ dài hạn',
    body: 'Lịch sử dữ liệu được bảo toàn qua đánh mốc thời gian. Thao tác tra cứu thông tin dễ dàng qua khung chat.',
  },
];

function StartButton({ onStart }) {
  return (
    <button
      onClick={onStart}
      className="inline-flex items-center gap-2.5 rounded-xl px-7 py-3.5 text-base font-semibold bg-primary text-white shadow-sm hover:bg-primary/90 transition-colors"
    >
      Dùng thử <ArrowRight size={18} />
    </button>
  );
}

// Sample lead card in HTML (not a screenshot) so it follows light / dark mode.
function SampleCard() {
  return (
    <div className="bg-background border border-border rounded-xl shadow-sm overflow-hidden">
      <div className="p-5 flex items-center gap-4 border-b border-border/50">
        <div className="flex-1">
          <div className="font-bold">Anh Minh <span className="text-muted font-normal text-sm ml-1">#12</span></div>
          <div className="text-sm text-muted">VF 8 · 2 ngày trước</div>
        </div>
        <div className="w-12 h-12 rounded-full font-bold text-lg border flex items-center justify-center bg-orange-500 text-white border-orange-600">77</div>
      </div>
      <div className="p-5">
        <div className="text-[10px] font-bold uppercase tracking-widest text-muted mb-2">Vì sao nóng</div>
        {/* Only reasons the engine can produce (src/scoring/reasons.py); 77 = barem v0 for these signals. */}
        <ul className="space-y-2 text-sm">
          <li className="flex items-start gap-2"><Paperclip size={14} className="mt-1 text-primary flex-shrink-0" /> Đã lái thử</li>
          <li className="ml-6 text-xs text-muted bg-surface border border-border rounded-lg px-3 py-2">
            "Anh Minh lái thử VF 8 sáng nay, ưng lắm" — ghi chú 12/10
          </li>
          <li className="flex items-start gap-2"><Paperclip size={14} className="mt-1 text-primary flex-shrink-0" /> Dự định mua trong 7 ngày tới</li>
          <li className="ml-6 text-xs text-muted bg-surface border border-border rounded-lg px-3 py-2">
            "Anh Minh gọi lại, chốt lấy xe ngày 18/10" — ghi chú 13/10
          </li>
          <li className="ml-6 text-xs text-muted">+ 3 lý do khác: đủ tài chính nếu vay · tự quyết định việc mua · đã chọn được một mẫu xe</li>
        </ul>
      </div>
    </div>
  );
}

export default function Landing({ onStart }) {
  return (
    <div className="min-h-screen bg-background text-textMain">
      <header className="border-b border-border">
        <div className="max-w-6xl mx-auto px-8 h-16 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <img src={logoSymbol} alt="" className="w-10" />
            <span className="text-lg font-semibold">AutoLead</span>
          </div>
          <ThemeToggle className="text-muted hover:bg-surface hover:text-textMain" />
        </div>
      </header>

      <section className="max-w-6xl mx-auto px-8 py-20 grid grid-cols-12 gap-12 items-center">
        <div className="col-span-7">
          <h1 className="text-3xl sm:text-4xl lg:text-[44px] font-bold leading-tight mb-6">
            <span className="text-primary">AutoLead</span>: Chấm điểm
            <br />
            và Quản trị Lead
          </h1>
          <p className="text-lg text-muted leading-relaxed mb-8 max-w-xl">
            Theo dõi và tối ưu công việc qua một khung chat. Tri thức chấm điểm lấy từ hãng xe, mỗi lý do đều có minh chứng.
          </p>
          <StartButton onStart={onStart} />
          <div className="text-[11px] text-muted/80 mt-3">Bản demo — dữ liệu khách là mock · Không cần tạo tài khoản.</div>
        </div>
        <div className="col-span-5">
          <SampleCard />
        </div>
      </section>

      <section className="border-t border-border">
        <div className="max-w-6xl mx-auto px-8 py-16 grid grid-cols-3 gap-10">
          {CORE_VALUES.map(({ icon: Icon, title, body }) => (
            <div key={title} className="flex gap-4 items-start">
              <div className="w-12 h-12 rounded-xl bg-primary/10 text-primary flex items-center justify-center flex-shrink-0">
                <Icon size={24} />
              </div>
              <div className="flex-1 flex flex-col">
                <div className="text-lg font-bold mb-2 min-h-[56px] flex items-start leading-snug">{title}</div>
                <p className="text-[15px] text-muted leading-relaxed min-h-[96px]">{body}</p>
              </div>
            </div>
          ))}
        </div>
      </section>

      <footer className="max-w-6xl mx-auto px-8 py-8 text-xs text-muted">
        AutoLead · Đội P-102 Softmax · AI20K Build Phase Cohort 4
      </footer>
    </div>
  );
}
