import logging
import os
from sqlalchemy import Column, Date, DateTime, String, VARCHAR, Boolean, exc, create_engine, ForeignKey
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, relationship
_logger = logging.getLogger(__name__)

try:
    gemsra_connection_string = os.environ['GEMSRA_CONNECTION_STRING']
except:
    _logger.error('GEMSRA_CONNECTION_STRING')
    #TODO - Define local config with this property
    # gemsra_connection_string = "mysql+mysqldb://root:root@127.0.0.1:3306/gemsra"
    gemsra_connection_string = "mysql+mysqldb://gemsra:Gemsra123$@gemsra-uat-cluster.cluster-ro-cbv5vaemhsts.us-east-1.rds.amazonaws.com:3306/gemsra"
    pass

engine = create_engine(gemsra_connection_string)
Session = sessionmaker(bind=engine)

Base = declarative_base()

class Person(Base):
    __tablename__ = 'CGS_PERSON'

    id = Column(VARCHAR(32), primary_key=True)
    lastname = Column(String)
    firstname = Column(String)

    # governance = relationship("Governance", back_populates="person", primaryjoin="CGS_PERSON.id==CGS_GOVERNANCE.person_id")

class Governance(Base):
    __tablename__ = 'CGS_GOVERNANCE'

    id = Column(VARCHAR(32), primary_key=True)
    title = Column(String)
    title_type = Column(String)
    term_start = Column(Date)
    term_end = Column(Date)
    last_elected = Column(Date)
    active = Column(Boolean)
    delete_ts = Column(DateTime)

    person_id = Column(VARCHAR(32), ForeignKey('CGS_PERSON.id'))

    person = relationship('Person')

    @staticmethod
    def _fetch():
        governance_list = []
        try:
            session = Session()
            # for demo purposes, fetching all governance records, in practice likely base this query on entity name
            governance_list = session.query(Governance).filter(Governance.delete_ts == None).all()
            session.close
        except exc.SQLAlchemyError as e:
            _logger.error("Unable to access gemsra data", e)
            pass
        return governance_list


    def __repr__(self):
        return "Governance(id='%s', title='%s', term_start='%s', active='%s')" % (
        self.id, self.title, self.term_start, self.active)

