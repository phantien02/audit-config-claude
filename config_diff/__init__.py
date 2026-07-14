"""config_diff - So sánh ngữ nghĩa config node mạng lõi Ericsson (EPC/AMF).

Hỗ trợ 2 định dạng:
  - NETCONF/YANG JSON  (.json)
  - CLI running-config Ericsson thụt lề (.txt)

Pipeline: parse -> IR -> normalize -> diff -> report (Excel + HTML).
"""

__version__ = "1.0.0"
