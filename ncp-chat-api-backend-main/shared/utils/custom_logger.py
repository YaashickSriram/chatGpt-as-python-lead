import os
import logging.config

# create a custom log formatter

class CustomFormatter(logging.Formatter):
    def format(self, record):
        # add custom fields to the log message
        record.pod_name = os.getenv('POD_NAME', 'POD_NAME_ID_UNDEFINED')
        record.product_name = os.getenv(
            'PRODUCT_NAME', 'PRODUCT_NAME_ID_UNDEFINED')
        record.environment = os.getenv(
            'ENVIRONMENT', 'ENVIRONMENT_ID_UNDEFINED')
        record.custom_log_txt = os.getenv(
            'CUSTOM_LOG_TEXT', 'CUSTOM_LOG_ID_UNDEFINED')

        record.service_name = 'PROBOT: NCP Chat Bot'
        record.trace_id = os.getenv('TRACE_ID', '')
        record.span_id = os.getenv('SPAN_ID', '')
        record.classname = os.getenv('classname', '')

        return super().format(record)


# create a logger instance
logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

# attach the custom formatter to the logger
handler = logging.StreamHandler()
handler.setFormatter(CustomFormatter(
    '[%(asctime)s]|%(pod_name)s|%(product_name)s|%(environment)s|%(custom_log_txt)s|%(levelname)s|[%(name)s]|%(service_name)s|%(trace_id)s|%(span_id)s|%(lineno)s|%(classname)s| - %(message)s'
))
logger.addHandler(handler)

logger.info('Project Astro: PROBOT - NCP Chat Bot Application Entered')
