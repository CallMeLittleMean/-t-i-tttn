from processor.data_processor import DataProcessor

processor = DataProcessor(domain='trungtamthuoc.com')
processor.process_batch(limit=2)
