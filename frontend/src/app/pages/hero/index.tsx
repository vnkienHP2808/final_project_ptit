import { useEffect } from 'react'
import { Link } from 'react-router-dom'
import { Icon, IconButton, StatusBadge, type IconName } from '@/shared/design-system'
import markSrc from '@/shared/design-system/assets/smallbiz-mark.png'
import useAuthenHook from '@/shared/hook/useAuthenHook'
import useThemeMode from '@/shared/hook/useThemeMode'

const features: Array<{ icon: IconName; title: string; description: string }> = [
  {
    icon: 'shopping-cart',
    title: 'Bán hàng',
    description: 'Lập hóa đơn, thanh toán tiền mặt hoặc chuyển khoản QR, quản lý khách hàng và công nợ.'
  },
  {
    icon: 'shopping',
    title: 'Kho & mua hàng',
    description: 'Quản lý sản phẩm, biến thể, mã vạch, nhà cung cấp, phiếu nhập và kiểm kê kho.'
  },
  {
    icon: 'bank',
    title: 'Tài chính & thuế',
    description: 'Đối soát ngân hàng, quản lý mức thuế VAT và theo dõi cảnh báo thuế suất của sản phẩm.'
  },
  {
    icon: 'team',
    title: 'Nhân sự',
    description: 'Quản lý nhân viên, chấm công, nghỉ phép, quy tắc lương và bảng lương theo vai trò.'
  }
]

/** Minh họa sản phẩm trong trang giới thiệu, tách biệt với dữ liệu doanh nghiệp. */
function WorkspacePreview() {
  return (
    <div className='hero-preview-wrap'>
      <div className='hero-preview' aria-label='Minh họa không gian làm việc SmallBiz'>
        <div className='hero-preview__rail' aria-hidden='true'>
          <img src={markSrc} alt='' />
          {(['home', 'shopping-cart', 'shopping', 'bank', 'team', 'robot'] as const).map((icon, index) => (
            <span key={icon} className={index === 0 ? 'is-active' : undefined}>
              <Icon name={icon} />
            </span>
          ))}
        </div>
        <div className='hero-preview__main'>
          <div className='hero-preview__heading'>
            <div>
              <p>Không gian làm việc · Dữ liệu minh họa</p>
              <h2>Chào anh/chị, Siêu thị Minh Anh</h2>
            </div>
            <span className='hero-preview__action'>
              <Icon name='plus' /> Tạo hóa đơn
            </span>
          </div>
          <div className='hero-preview__stats'>
            <div>
              <span>Doanh thu hôm nay</span>
              <strong>18,5 tr đ</strong>
              <small>+12% so với hôm qua</small>
            </div>
            <div>
              <span>Hóa đơn bán hàng</span>
              <strong>146</strong>
              <small>Tiền mặt 58 · Chuyển khoản 88</small>
            </div>
            <div>
              <span>Chờ đối soát</span>
              <strong>3 giao dịch</strong>
              <small>1 lệch số tiền</small>
            </div>
          </div>
          <div className='hero-preview__table-wrap'>
            <table className='hero-preview__table'>
              <thead>
                <tr>
                  <th>Mã hóa đơn</th>
                  <th>Khách hàng</th>
                  <th>Tổng tiền</th>
                  <th>Trạng thái</th>
                </tr>
              </thead>
              <tbody>
                <tr>
                  <td>HD-0146</td>
                  <td>Khách lẻ</td>
                  <td>245.000 đ</td>
                  <td>
                    <StatusBadge kind='invoice' status='COMPLETED' label='Hoàn tất' />
                  </td>
                </tr>
                <tr>
                  <td>HD-0145</td>
                  <td>Nguyễn Văn Hùng</td>
                  <td>1.250.000 đ</td>
                  <td>
                    <StatusBadge kind='invoice' status='DRAFT' label='Chờ thanh toán' />
                  </td>
                </tr>
                <tr>
                  <td>HD-0144</td>
                  <td>Cửa hàng Thu Hà</td>
                  <td>3.480.000 đ</td>
                  <td>
                    <StatusBadge kind='invoice' status='COMPLETED' label='Hoàn tất' />
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>
      </div>
      <div className='hero-ai-preview'>
        <div className='hero-ai-preview__title'>
          <span>
            <Icon name='robot' />
          </span>
          Trợ lý thuế
        </div>
        <p className='hero-question'>Cần kiểm tra gì trước khi áp dụng thuế suất?</p>
        <p>
          Đối chiếu loại hàng hóa, thời điểm áp dụng và căn cứ pháp luật. Anh/chị có thể mở nguồn trích dẫn để kiểm tra
          trước khi quyết định.
        </p>
        <span className='hero-source'>
          <Icon name='book' /> Câu trả lời kèm căn cứ pháp lý
        </span>
      </div>
    </div>
  )
}

export default function HeroPage() {
  const { isLogin } = useAuthenHook()
  const { mode, toggle } = useThemeMode()
  const destination = isLogin ? '/' : '/login'
  const action = isLogin ? 'Mở không gian làm việc' : 'Đăng nhập và bắt đầu'

  useEffect(() => {
    const previous = document.title
    document.title = 'SmallBiz Manager — Quản lý rõ ràng. Quyết định vững vàng.'
    return () => {
      document.title = previous
    }
  }, [])

  return (
    <div className='hero-page'>
      <a href='#hero-main' className='hero-skip'>
        Đến nội dung chính
      </a>
      <header className='hero-header hero-container'>
        <Link to='/gioi-thieu' className='hero-brand' aria-label='SmallBiz Manager — Giới thiệu'>
          <img src={markSrc} alt='' />
          <span>
            SmallBiz<span>Manager</span>
          </span>
        </Link>
        <nav aria-label='Điều hướng giới thiệu'>
          <a href='#tinh-nang'>Tính năng</a>
          <a href='#tro-ly'>Trợ lý thuế</a>
          <a href='#bat-dau'>Bắt đầu</a>
        </nav>
        <div className='hero-header__actions'>
          <IconButton
            icon='bulb'
            label={mode === 'dark' ? 'Chuyển sang giao diện sáng' : 'Chuyển sang giao diện tối'}
            onClick={toggle}
          />
          <Link to={destination} className='hero-button hero-button--dark'>
            {isLogin ? 'Vào ứng dụng' : 'Đăng nhập'}
          </Link>
        </div>
      </header>
      <main id='hero-main'>
        <section className='hero-intro hero-container' aria-labelledby='hero-title'>
          <div className='hero-announcement'>
            <span>
              <Icon name='robot' />
            </span>
            Trợ lý thuế có trích dẫn pháp luật
          </div>
          <h1 id='hero-title'>
            Quản lý rõ ràng.
            <br />
            <span>Quyết định vững vàng.</span>
          </h1>
          <p className='hero-lead'>
            Bán hàng, kho, đối soát ngân hàng, nhân sự và thuế — trong một không gian làm việc dành cho siêu thị và cửa
            hàng nhỏ tại Việt Nam.
          </p>
          <div className='hero-intro__actions'>
            <Link to={destination} className='hero-button hero-button--primary'>
              {action}
            </Link>
            <a href='#tinh-nang' className='hero-button hero-button--secondary'>
              Xem cách hoạt động
            </a>
          </div>
          <p className='hero-caption'>Một không gian làm việc, phân quyền theo từng vai trò.</p>
          <WorkspacePreview />
        </section>
        <section id='tinh-nang' className='hero-features hero-container' aria-labelledby='features-title'>
          <p className='hero-section-label'>Một không gian, mọi nghiệp vụ</p>
          <h2 id='features-title'>
            Từ quầy thu ngân
            <br />
            đến quản lý thuế
          </h2>
          <div className='hero-features__grid'>
            {features.map(({ icon, title, description }) => (
              <article key={title}>
                <span className='hero-feature-icon'>
                  <Icon name={icon} />
                </span>
                <h3>{title}</h3>
                <p>{description}</p>
              </article>
            ))}
          </div>
        </section>
        <section id='tro-ly' className='hero-assistant hero-container' aria-labelledby='assistant-title'>
          <div>
            <p className='hero-section-label hero-section-label--ai'>Trợ lý thuế & kế toán</p>
            <h2 id='assistant-title'>
              Hỏi rõ vấn đề.
              <br />
              Hiểu rõ căn cứ.
            </h2>
            <p className='hero-assistant__description'>
              Đặt câu hỏi trong ngữ cảnh doanh nghiệp và sản phẩm đang xem. Theo dõi nguồn trích dẫn, xem lại lịch sử và
              quản lý những điều trợ lý ghi nhớ.
            </p>
            <ul>
              {[
                'Tra cứu thuế và kế toán kèm căn cứ pháp luật',
                'Kiểm tra thuế suất và theo dõi cảnh báo sản phẩm',
                'Tính thuế theo kỳ từ dữ liệu đã ghi nhận',
                'Xem Kho luật, quản lý bộ nhớ và gửi góp ý câu trả lời'
              ].map((text) => (
                <li key={text}>
                  <Icon name='check-circle' />
                  {text}
                </li>
              ))}
            </ul>
          </div>
          <div className='hero-assistant__demo'>
            <div className='hero-ai-preview__title'>
              <span>
                <Icon name='robot' />
              </span>
              Trợ lý thuế & kế toán
            </div>
            <p className='hero-question'>Anh/chị muốn xem lại câu trả lời về hóa đơn trả hàng.</p>
            <div className='hero-history-demo'>
              <div>
                <Icon name='history' />
                <strong>Lịch sử trò chuyện</strong>
                <Icon name='search' />
              </div>
              <p>
                Hóa đơn trả hàng<span>Hướng dẫn và nguồn trích dẫn đã lưu</span>
              </p>
              <p>
                Kiểm tra mức thuế VAT<span>Đối chiếu theo sản phẩm đang xem</span>
              </p>
              <p>
                Thuế theo kỳ<span>Ước tính từ dữ liệu doanh nghiệp</span>
              </p>
            </div>
            <span className='hero-source'>
              <Icon name='book' /> Mở lại hội thoại, kiểm tra lại căn cứ
            </span>
            <p className='hero-caption'>
              Minh họa giao diện. Trợ lý có thể sai; kiểm tra nguồn trích dẫn trước khi áp dụng.
            </p>
          </div>
        </section>
        <section id='bat-dau' className='hero-start hero-container' aria-labelledby='start-title'>
          <div>
            <img src={markSrc} alt='' />
            <h2 id='start-title'>Bắt đầu quản lý cửa hàng rõ ràng hơn từ hôm nay</h2>
            <p>Đăng nhập để quản lý nghiệp vụ, theo dõi dữ liệu và trao đổi với trợ lý trong cùng một không gian.</p>
            <Link to={destination} className='hero-button hero-button--primary'>
              {action}
            </Link>
          </div>
        </section>
      </main>
      <footer className='hero-footer hero-container'>
        <span>
          <img src={markSrc} alt='' />© {new Date().getFullYear()} SmallBiz Manager
        </span>
        <div>
          <a href='#tinh-nang'>Tính năng</a>
          <a href='#tro-ly'>Trợ lý thuế</a>
          <Link to={destination}>{isLogin ? 'Vào ứng dụng' : 'Đăng nhập'}</Link>
        </div>
      </footer>
    </div>
  )
}
