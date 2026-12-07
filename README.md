<p align="center">
  <img src="banking-cover.svg" width="100%" alt="Banking Lakehouse portfolio cover showing S3, Glue, Athena, QuickSight and SageMaker">
</p>

<p align="center">
  <a href="banking-cover.svg">Open animated cover</a> ·
  <a href="architecture-3d.html">Explore the 3D architecture</a> ·
  <a href="REBUILD.md">Rebuild guide</a>
</p>

# Banking Lakehouse, Risk Analytics & AI Platform

Hồ sơ triển khai lab và kịch bản trình diễn. Dữ liệu Bronze của lab và kết quả dự báo trong hồ sơ có nguồn gốc mô phỏng.

## Kiến trúc đã xác minh

| Thành phần | Môi trường | Vai trò |
|---|---|---|
| S3 và Glue Catalog | Rubber Ducking, Stockholm, <LAKE_ACCOUNT_ID> | Bucket <LAKE_BUCKET>, catalog Bronze/Silver/Gold |
| Athena và QuickSight | Stockholm, <ANALYTICS_ACCOUNT_ID> | Nguồn Banking Athena Cross Account, workgroup banking-bi, SPICE và Direct Query |
| SageMaker Processing | Stockholm, <ANALYTICS_ACCOUNT_ID> | Fit mô hình, rolling backtest, xuất artifacts S3 |

Luồng báo cáo: S3 Bronze → chuẩn hóa khoản vay và ngoại lệ → Silver → snapshot tổng hợp Gold → Athena cross-account → QuickSight. Luồng dự báo: SageMaker Processing → S3 output riêng → S3 manifest → QuickSight SPICE → SageMaker Forecast — Simulated. Chuỗi dự báo được sinh riêng do Bronze không có quy tắc xác nhận bút toán giải ngân và lãi thực thu.

## Dựng lake theo thứ tự

1. Chọn Stockholm cho S3, Glue và Athena. Dùng bucket riêng cho môi trường dựng lại. Giữ các prefix bronze/, silver/, gold/ và thư mục kết quả truy vấn tách nhau.
2. Chuẩn bị gói Bronze 21 bảng trong môi trường lab. Đưa từng CSV lên prefix tương ứng, giữ header, kiểu tiền chính xác và nhãn mô phỏng. Kiểm tra null, khóa trùng, ngày và tiền tệ trước khi biến đổi.
3. Đăng ký bảng Glue/Athena từ schema CSV. Catalog lab có hai bảng Bronze được đăng ký là prf_ln và stg_loan_attributes. 21 bảng CSV nằm trong S3, trong đó PRF_HIST, STG_GL_POSTING, PRF_EFTPAY và STG_PAYMENT_META đã được kiểm tra.
4. Silver: dim_loan_account chuẩn hóa khoản vay tại snapshot, giữ currency và khóa tài khoản; dq_loan_exceptions theo dõi ngoại lệ dữ liệu. Khi nối bảng khoản vay và thuộc tính, kiểm tra khóa tài khoản, khách hàng và cardinality trước khi tổng hợp. Dùng DECIMAL cho số tiền, DATE cho snapshot và quy tắc DPD nhất quán.
5. Gold: xây sáu mart bên dưới từ các bảng đã kiểm tra. Chạy thử trên prefix phát triển và so sánh số dòng theo grain trước khi đưa vào báo cáo. Tách tiền tệ, kiểm tra ngày snapshot và đối chiếu tổng dư nợ giữa các mart.
6. Tạo quyền đọc Athena cross-account theo phạm vi bảng và prefix. Lab dùng QuickSightBankingBridgeRole ở tài khoản báo cáo để chuyển sang BankingGoldReadRole ở Rubber Ducking. Kiểm tra cả Glue metadata, S3 object access và workgroup trước khi tạo dataset.
7. Kết nối các mart với QuickSight. Sáu mart dùng SPICE. Pie chart DPD dùng Direct Query từ mart_credit_risk_daily qua Athena. Kiểm tra ingestion, bộ lọc ngày/tiền tệ và số liệu trên visualization trước khi publish.

## Gold và kiểm tra số liệu

| Mart | Grain cần kiểm tra | Dòng SPICE đã quan sát |
|---|---|---:|
| mart_lending_portfolio_daily | snapshot × tiền tệ | 1 |
| mart_credit_risk_daily | snapshot × tiền tệ | 1 |
| mart_branch_performance_daily | snapshot × tiền tệ × chi nhánh | 20 |
| mart_customer_segment_daily | snapshot × tiền tệ × phân khúc | 4 |
| mart_customer_concentration_daily | snapshot × tiền tệ | 1 |
| mart_data_quality_daily | snapshot × tiền tệ × phạm vi quy tắc | 1 |

Tại VND ngày 20/11/2026: 500 khoản vay, 434 khách hàng, 17 khoản quá hạn, tổng dư nợ 280.274.000.000 VND. Tỷ lệ khoản vay quá hạn = 17/500 = 3,40%. Dư nợ quá hạn = 8.222.000.000 VND, tỷ lệ = 2,93%. PAR30 = dư nợ DPD30+ / tổng dư nợ = 1,12%. Dư nợ bình quân = tổng dư nợ / số khoản vay = 560,548 triệu VND. Không cộng số dư qua nhiều ngày khi diễn giải KPI snapshot. Cần DISTINCT theo khóa tại đúng grain khi tính số khách hàng.

DPD buckets: Current = total − DPD1+, 1–29 = DPD1+ − DPD30+, 30–59 = DPD30+ − DPD60+, 60–89 = DPD60+ − DPD90+, 90+ = DPD90+. SQL mẫu trong sql/. Dữ liệu lab chỉ có một snapshot thật từ nguồn mart trong kỳ chọn. Bản thân lab dùng dữ liệu mô phỏng.

## SageMaker và baseline

Job cuối banking-simulated-cashflows-v3 dùng một ml.t3.medium với MaxRuntimeInSeconds=900, chạy tại eu-north-1. Mô hình hồi quy tuyến tính với xu hướng ngày và hệ số riêng theo thứ trong tuần, fit độc lập cho giải ngân, thu gốc và thu lãi. Baseline là giá trị cùng thứ tuần trước. Mỗi lần fit dùng dữ liệu trước ngày dự báo. Tám cửa sổ kiểm thử không chồng lấn, mỗi cửa sổ bảy ngày. MAE = trung bình trị tuyệt đối sai số, RMSE = căn bậc hai trung bình bình phương sai số. Giảm sai số = (baseline − model) / baseline.

Bộ sinh mô phỏng dùng seed 20261207, hiệu ứng thứ trong tuần, xu hướng và hiệu ứng cuối tháng, số tiền mỗi giao dịch lấy từ phân phối log-normal. 82.118 giao dịch, 730 ngày từ 21/11/2024 đến 20/11/2026. Forecast 21–27/11/2026. Bộ mô phỏng được tạo với hiệu ứng theo thứ và xu hướng, nên kết quả thử nghiệm chỉ minh họa khả năng đánh giá mô hình.

| Dòng tiền | Tổng dự báo VND | MAE giảm | RMSE giảm |
|---|---:|---:|---:|
| Disbursements | 36.831.062.666 | 33,8% | 37,1% |
| Principal Collected | 25.861.890.023 | 15,6% | 22,7% |
| Interest Collected | 2.419.518.011 | 10,4% | 14,1% |

Artifacts AWS tại s3://aws-athena-query-results-eu-north-1-<ANALYTICS_ACCOUNT_ID>/simulated/sagemaker/banking-simulated-cashflows-v3/output/. Gồm simulated_transactions.csv, model.json, forecast_next_7_days.csv, forecast_metrics.csv và backtest_7day.csv. Mã dựng lại có thể chạy cục bộ trong model/. Job hoàn thành theo chế độ batch.

QuickSight dùng 2.211 dòng series (737 ngày × 3 dòng tiền) và 6 dòng metrics. Mỗi KPI cộng 7 ngày của Model Forecast, chia 10^9 và làm tròn để hiển thị. Bảng backtest giữ đơn vị VND. Bộ lọc của bảng KPI chỉ áp dụng cho 21–27/11/2026.

## Trình diễn

- Mở Executive Overview, chọn VND và dùng 20/11/2026 để giải thích snapshot, dư nợ, overdue rate và DPD mix.
- Chuyển sang SageMaker Forecast — Simulated. Giới thiệu ba KPI trên cùng, phần đậm là dự báo mô hình và nét đứt là baseline.
- Giải thích kết quả theo tám cửa sổ 7 ngày cùng MAE/RMSE, rồi nêu điều kiện cần để chạy trên dòng tiền thật gồm mapping giao dịch, ngày hạch toán, tiền tệ và phần lãi thu riêng.



## Phạm vi tái lập

Gói gồm số liệu kiểm chứng và mã dự báo tái lập. Hướng dẫn Silver/Gold mô tả lineage và kiểm thử. SQL được gắn nhãn mẫu. Terraform, Glue job source và DDL/ETL gốc của toàn bộ sáu mart chưa được trích xuất từ môi trường AWS.
